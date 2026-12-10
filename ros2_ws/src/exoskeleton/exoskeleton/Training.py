import os

import numpy as np
import joblib
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, DurabilityPolicy
from std_msgs.msg import String
from mindrove.board_shim import BoardShim, BoardIds
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.neighbors import KNeighborsClassifier
from std_srvs.srv import Trigger
from skl2onnx import convert_sklearn
from skl2onnx.common.data_types import FloatTensorType

from interfaces.msg import MultiArrayTime
from exoskeleton.signal_processing import signal_processing
from exoskeleton.feature_extraction import Feature_extraction

"""
How to train a new model
    1. Start the system with the launch file. Training starts together with the other nodes:
           ros2 launch exoskeleton everything.launch.py
       Setup starts the EMG stream, so Read_EMG publishes on /exo/raw_EMG.
       Time_synchronizer, Classification and Admittance wait until a model path arrives on /exo/model_path.
    2. When the user is ready, press the start button in Foxglove (a Service Call panel that calls
       /exo/start_training with the request {}). The next EMG block starts the procedure, and the node
       logs a countdown:
           Get ready 5 s -> Flexion 15 s -> Pause 5 s -> Extension 15 s -> Pause 5 s -> Other 15 s
    3. The EMG is filtered with the same code as Signal_Processing. The first and last Trim_s seconds of
       each phase are removed, and windows (100 samples, step 50) are cut from one gesture at a time, so every
       window holds one gesture only. The windows are turned into features with the
       same code as Feature_extraction. The model from create_model() is trained on them.
    4. The model is saved as gesture_model.pkl (or gesture_model_1.pkl, _2 ... if the name is taken) in
       Model_folder, and the path is published on /exo/model_path. The waiting nodes then start, and the
       IMU node sets a new zero position after about 5 s (the arm must be still in neutral).

How to use an earlier model instead (no training)
    1. Start the launch file as above, but do not press the start button.
    2. In a second terminal, publish the path of the model. The command sends it three times and stops by itself:
           ros2 topic pub -r 1 -t 3 /exo/model_path std_msgs/msg/String "{data: '<path to .pkl>'}" --qos-durability transient_local
       The durability must be transient_local, otherwise the waiting nodes do not receive the message.
       Keep the arm still in neutral for about 5 s after the command has stopped, while the IMU zero position is set.
"""


def create_model():
    """The classifier that is trained."""
    return make_pipeline(StandardScaler(), KNeighborsClassifier(3, weights="distance"))

def get_filename(path, filename):
    """Return a file path in path that does not exist yet: filename, or filename_1, filename_2 ... if it is taken"""
    name, extension = os.path.splitext(filename)

    counter = 1
    new_filename = os.path.join(path, filename)

    while os.path.exists(new_filename):
        new_filename = os.path.join(path, f"{name}_{counter}{extension}")
        counter += 1

    return new_filename

# The procedure: (text shown to the user, duration in seconds, label or None when nothing is recorded)
# The labels are the classes the admittance node expects: 2 = flexion, 3 = extension, 4 = other
PHASES = [
    ("Get ready", 5, None),
    ("Flexion", 15, 2),
    ("Pause", 5, None),
    ("Extension", 15, 3),
    ("Pause", 5, None),
    ("Other", 15, 4),
]


class Training(Node):
    def __init__(self):
        super().__init__("Training")

        self.sampling_rate = BoardShim.get_sampling_rate(BoardIds.MINDROVE_WIFI_BOARD)   # Sampling rate in Hz
        self.n_channels = 8                                                              # Number of EMG channels

        # Declare parameters. Window and thresholds must be the same as in Signal_Processing and Feature_extraction
        self.declare_parameter("Raw_EMG_topic", "/exo/raw_EMG")
        self.declare_parameter("Model_path_topic", "/exo/model_path")
        self.declare_parameter("Model_folder", "/workspace/src/exoskeleton/ML models")
        self.declare_parameter("Window_ms", 200.0)      # Length of each window in ms
        self.declare_parameter("Window_step", 50)       # Samples between the start of two windows (as in ML_trainer)
        self.declare_parameter("Wamp_threshold", 25)
        self.declare_parameter("ssc_threshold", 114)
        self.declare_parameter("Quality_of_service", 10)
        self.declare_parameter("Trim_s", 1.0)       # Seconds removed from the start and the end of every phase
        self.declare_parameter("Start_training_service", "/exo/start_training")

        # Get the parameter values
        self.raw_emg_topic = self.get_parameter("Raw_EMG_topic").value
        self.model_path_topic = self.get_parameter("Model_path_topic").value
        self.model_folder = self.get_parameter("Model_folder").value
        window_ms = self.get_parameter("Window_ms").value
        self.window_step = self.get_parameter("Window_step").value
        self.wamp_threshold = self.get_parameter("Wamp_threshold").value     # Used by Feature_extraction.feature_extraction
        self.ssc_threshold = self.get_parameter("ssc_threshold").value       # Used by Feature_extraction.feature_extraction
        self.qos = self.get_parameter("Quality_of_service").value
        self.start_service_name = self.get_parameter("Start_training_service").value
        trim_s = self.get_parameter("Trim_s").value


        # Convert the window length from ms to samples (100 samples at 500 Hz and 200 ms)
        self.window_samples = int(round(window_ms / 1000 * self.sampling_rate))

        # Convert the trim from seconds to samples (500 samples at 500 Hz and 1 s)
        self.trim_samples = int(round(trim_s * self.sampling_rate))

        # Filter coefficients and filter states. The method of the signal processing node is called with
        # this node as "self", so the training data is filtered by exactly the same code as in the running system
        signal_processing.filtering(self, self.sampling_rate)

        # --- What the node remembers ---
        self.phase_index = None        # Index in PHASES. None until the training has been started
        self.phase_start = None        # Time the current phase started
        self.last_logged_second = None # So the countdown is only logged once per second
        self.current_blocks = []       # Filtered blocks of the current gesture phase (stays empty in pauses)
        self.recordings = []           # One (label, filtered and trimmed samples 8 x n) per gesture
        self.done = False              # True when all phases are over
        self.start_requested = False   # True when the start button has been pressed

        # Subscribe to the raw EMG from Read_EMG
        self.raw_emg_subscription = self.create_subscription(
            MultiArrayTime,
            self.raw_emg_topic,
            self.raw_emg_callback,
            self.qos
        )

        # Publisher for the path of the trained model. TRANSIENT_LOCAL keeps the last message, so the waiting
        # nodes (Time_synchronizer, Classification, Admittance) receive it even if they subscribe after it was published
        model_path_qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.model_path_publisher = self.create_publisher(String, self.model_path_topic, model_path_qos)

        # Service that starts the training. It is called from a Service Call panel in Foxglove (the start button)
        self.start_service = self.create_service(Trigger, self.start_service_name, self.start_training_callback)

        # Timer that moves through the phases and logs the countdown
        self.phase_timer = self.create_timer(0.1, self.phase_timer_callback)

        self.get_logger().info("Training node initialized. Press Start in Foxglove when the user is ready")


    def start_training_callback(self, request, response):
        """Called when the start button in Foxglove calls the service /exo/start_training"""

        if self.start_requested:
            response.success = False
            response.message = "Training has already been started"
        else:
            self.start_requested = True
            response.success = True
            response.message = "Training starts with the next EMG block"
            self.get_logger().info("Start of training requested")
        return response

    # =========================================================================
    # Receiving EMG
    # Every raw EMG block from Read_EMG is filtered here and kept if a gesture phase is running
    # =========================================================================

    def raw_emg_callback(self, msg):
        """Filter every block and keep it if the current phase has a label"""

        if self.done:
            return

        emg_data = np.reshape(msg.data, (msg.rows, msg.cols))   # Restore the 8 x n matrix
        if emg_data.shape[1] == 0:
            return

        # Filter every block, also in the pauses, so the filter states follow the signal without gaps
        filtered = signal_processing.process(self, emg_data)

        if self.phase_index is None:     # The first EMG block starts the procedure
            if self.start_requested:     # The start button has been pressed: this block starts the procedure
                self.start_phase(0)
            return                       # The first phase is Get ready, so this block is not stored

        label = PHASES[self.phase_index][2]
        if label is not None:            # None = Get ready or Pause: the block is filtered but not stored
            self.current_blocks.append(filtered)    

    # =========================================================================
    # Phases
    # Steps through PHASES on a timer, tells the user what to do, and stores each gesture when it ends
    # =========================================================================

    def start_phase(self, index):
        """Start a phase and tell the user what to do"""

        self.phase_index = index
        self.phase_start = self.get_clock().now()
        self.last_logged_second = None
        self.current_blocks = []

        name, duration, label = PHASES[index]
        self.get_logger().info(f"===== {name.upper()} for {duration} s =====")

    def end_phase(self):
        """Join, trim and store the samples of the phase that is over, if it had a label"""

        name, duration, label = PHASES[self.phase_index]
        if label is None or len(self.current_blocks) == 0:
            return

        data = np.concatenate(self.current_blocks, axis=1)      # Join the blocks into one 8 x n array

        # Remove the first and the last trim_samples, where the user may still be starting or already stopping
        # the movement. Only the middle of the phase is used for training
        # data[:, a:b] = all 8 channels, samples a up to (not including) b
        trimmed = data[:, self.trim_samples:data.shape[1] - self.trim_samples]
        if trimmed.shape[1] < self.window_samples:
            self.get_logger().error(f"{name}: too few samples after trimming ({trimmed.shape[1]}), the phase is not used")
            return

        self.recordings.append((label, trimmed))
        self.get_logger().info(f"{name}: {data.shape[1]} samples recorded, {trimmed.shape[1]} used after trimming")

    def phase_timer_callback(self):
        """Log the countdown and move to the next phase when the time is up"""

        if self.phase_index is None or self.done:
            return

        name, duration, label = PHASES[self.phase_index]
        elapsed = (self.get_clock().now() - self.phase_start).nanoseconds / 1e9     # Seconds since the phase started

        if elapsed >= duration:
            self.end_phase()                                # First store the phase that is over ...
            if self.phase_index + 1 < len(PHASES):
                self.start_phase(self.phase_index + 1)      # ... then start the next phase
            else:
                self.done = True                            # No more phases: stop receiving EMG and train
                self.get_logger().info("Recording finished. Training the model ...")
                self.train_and_save()
            return

        remaining = int(np.ceil(duration - elapsed))    # Round up, so the countdown shows 15, 14 ... 1 and never 0
        if remaining != self.last_logged_second:        # Only log when the second changes
            self.last_logged_second = remaining
            self.get_logger().info(f"{name}: {remaining} s")

    # =========================================================================
    # Training
    # Turns the stored gestures into windows and features, trains the model, saves it and publishes the path
    # =========================================================================

    def train_and_save(self):
        """Cut the recordings into windows, extract features, train the model, save it and publish the path"""

        if len(self.recordings) == 0:
            self.get_logger().error("No data was recorded, so no model can be trained")
            return

        features = []
        labels = []
        # Windows are cut from one gesture at a time, so a window never contains data from two gestures
        # and its label is always the gesture it was recorded in
        for label, data in self.recordings:
            # The last window starts window_samples before the end, so every window is a full 100 samples
            for start in range(0, data.shape[1] - self.window_samples + 1, self.window_step):
                window = data[:, start:start + self.window_samples]
                # The method of the feature extraction node is called with this node as "self" (same code as at runtime)
                features.append(Feature_extraction.feature_extraction(self, window).flatten())
                labels.append(label)

        if len(set(labels)) < 2:        # A classifier needs at least two classes to tell apart
            self.get_logger().error("Too little data to train a model (fewer than two classes have windows)")
            return

        x = np.array(features)
        y = np.array(labels)
        model = create_model()
        model.fit(x, y)
        self.get_logger().info(f"Model trained on {x.shape[0]} windows, classes {model.classes_}")

        # Save the model with the same naming as ML_trainer: gesture_model.pkl, then gesture_model_1.pkl, _2 ...
        os.makedirs(self.model_folder, exist_ok=True)
        path = get_filename(self.model_folder, "gesture_model.onnx")

        initial_type = [("input", FloatTensorType([None, x.shape[1]]))]
                # zipmap False: the probabilities are saved as a plain array (one column per class) instead of a list of dicts
        onnx = convert_sklearn(model, initial_types=initial_type,
                               options={KNeighborsClassifier: {"zipmap": False}})
        with open(path, "wb") as f:
            f.write(onnx.SerializeToString())


        
       # joblib.dump(onnx, path)

        msg = String()
        msg.data = path
        self.model_path_publisher.publish(msg)
        self.get_logger().info(f"Model saved and published: {path}")
        self.get_logger().info("Keep the arm still in neutral for about 5 s while the IMU zero position is set")


def main(args=None):
    rclpy.init(args=args)
    node = Training()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()