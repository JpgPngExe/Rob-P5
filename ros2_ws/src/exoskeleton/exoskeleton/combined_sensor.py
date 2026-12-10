import rclpy
from rclpy.node import Node
from std_srvs.srv import Trigger
from mindrove.board_shim import BoardShim, BoardIds, MindRoveInputParams
from std_msgs.msg import Float64, String
from interfaces.msg import MultiArrayTime, IMU
import serial
import numpy as np
from scipy.spatial.transform import Rotation
from rclpy.qos import QoSProfile, DurabilityPolicy


"""
Ved selvstændig test kan noden startes med --ros-args -p node_test:=true
"""


class read_sensors(Node):
    def __init__(self):
        super().__init__('Read_EMG')

        # Declare parameters for sampling rate and output topic
        self.board_id = BoardIds.MINDROVE_WIFI_BOARD
        self.emg_channels = BoardShim.get_exg_channels(BoardIds.MINDROVE_WIFI_BOARD)[:8] # Get the indices of the first eight EMG channels
        self.sampling_rate = BoardShim.get_sampling_rate(BoardIds.MINDROVE_WIFI_BOARD)   # Get the device's sampling rate in Hz
        self.timestamp_channel = BoardShim.get_timestamp_channel(BoardIds.MINDROVE_WIFI_BOARD) # Get the index of the timestamp channel
        
        # Declare parameters for sampling rate and output topic
        self.declare_parameter('Output_topic', '/exo/raw_EMG')
        self.declare_parameter('Read_period', 0.05)
        self.declare_parameter('Node_test', False)
        self.declare_parameter("Quality_of_service", 10)
        self.declare_parameter("Timer_period", 1.0)
        self.declare_parameter("IMU_topic", '/exo/raw_imu')
        self.declare_parameter("Model_path_topic", "/exo/model_path")
        self.declare_parameter("Timeout", 5)
        # Get the parameter values
        self.qos = self.get_parameter("Quality_of_service").value
        self.output_topic = self.get_parameter('Output_topic').get_parameter_value().string_value
        self.read_period = self.get_parameter('Read_period').get_parameter_value().double_value
        self.node_test = self.get_parameter('Node_test').get_parameter_value().bool_value
        
        self.timer_period = self.get_parameter("Timer_period").value
        self.imu_topic = self.get_parameter("IMU_topic").value
        self.model_path_topic = self.get_parameter("Model_path_topic").value
        self.timeout = self.get_parameter("Timeout").value
        self.last_publish = self.get_clock().now()
        self.elapsed = 0.0

        # Create a publisher for the EMG data
        self.board_id = BoardIds.MINDROVE_WIFI_BOARD
        self.mindrove_connection = None
        self.streaming = False


        # Create a timer to read data from the MindRove at the specified period
        self.read_timer = self.create_timer(self.read_period, self.read_sensors, autostart=False)

        # Create a service to start the EMG data stream
        self.start_emg_service = self.create_service(Trigger,'/exo/start_emg',self.connect_mindrove)

        # Create a publisher for the EMG data
        self.raw_emg_publisher = self.create_publisher(MultiArrayTime, self.output_topic, self.qos)

        self.offset_publisher = self.create_publisher(Float64, '/exo/emg_offset', self.qos)

        if self.node_test:
            self.test_connect_mindrove()
            self.get_logger().info('EMG stram started in test mode')

        self.get_logger().info('Read EMG Node has been started')

        try:
            self.arduinoData = serial.Serial('/dev/ttyACM0',115200, timeout=0.02)
            self.get_logger().info("Connected to ESP32 on /dev/ttyACM0")
        except serial.SerialException:
            try:
                self.arduinoData = serial.Serial('/dev/ttyACM1',115200, timeout=0.02)
                self.get_logger().info("Connected to ESP32 on /dev/ttyACM1")
            except serial.SerialException as e:
                self.get_logger().error(f"Failed to connect ESP32: {e}")
                raise

        # Create publisher for arduino output
        self.publisher = self.create_publisher(IMU, self.imu_topic, self.qos)
        self.check_timer = self.create_timer(self.timer_period, self.check_publish)

        self.get_logger().info("Serial node initialized")
        #self.start_time = self.get_clock().now().nanoseconds  # Store the start time in nanoseconds

        # Zero position: the relative rotation is stored (at startup, and again when a model is ready)
        # and subtracted from all later samples, so the angle starts at 0.
        self.R_zero = None        # relative rotation used as zero (set later)
        self.zero_delay = 100     # samples to wait before setting zero (~5 s at 20 Hz)
        self.sample_count = 0     # number of samples received so far

        # Set a new zero position when a model is ready, right before the exoskeleton is used.
        # TRANSIENT_LOCAL must match the training node, so the message is received even if it came earlier
        model_path_qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.model_path_subscriber = self.create_subscription(
            String, self.model_path_topic, self.model_path_callback, model_path_qos
        )


    def test_connect_mindrove(self):
        try:
            # Create a connection to the MindRove board
            parameters = MindRoveInputParams()
            parameters.ip_address = "192.168.4.2"

            # Create a connection to the MindRove board
            self.mindrove_connection = BoardShim(BoardIds.MINDROVE_WIFI_BOARD, parameters)
            self.mindrove_connection.prepare_session()
            self.mindrove_connection.start_stream()

            # Start the timer to read data from the MindRove at the specified period    
            self.streaming = True
            self.read_timer.reset()

            self.get_logger().info('EMG_Read have started EMG stream')  

        except Exception as e:    
            # If the connection fails, set the response to indicate failure and log the error        
            self.get_logger().error(f"Failed to connect to MindRove: {e}")
        return

    def connect_mindrove(self, request, response):
        if self.streaming:
            response.success = True
            response.message = "MindRove is already streaming"
            return response
        try:
            # Create a connection to the MindRove board
            parameters = MindRoveInputParams()
            parameters.ip_address = "192.168.4.2"

            # Create a connection to the MindRove board
            self.mindrove_connection = BoardShim(BoardIds.MINDROVE_WIFI_BOARD, parameters)
            self.mindrove_connection.prepare_session()
            self.mindrove_connection.start_stream()

            # Start the timer to read data from the MindRove at the specified period    
            self.streaming = True
            self.read_timer.reset()

            # If the connection is successful, set the response to indicate success
            response.success = True
            response.message = "Connected to MindRove successfully"  

            self.get_logger().info('EMG_Read have started EMG stream')  
            
        except Exception as e:    
            # If the connection fails, set the response to indicate failure and log the error        
            response.success = False
            response.message = f"Failed to connect to MindRove: {e}"
            self.get_logger().error(response.message)
        return response

    def read_sensors(self):
        """Read and publish all samples available since the previous read"""

        # If the streaming is not active, return early
        if not self.streaming:
            self.get_logger().warn('MindRove is not streaming. EMG not started yet or has been stopped.')
            return

        try:
            # Get the latest data from the MindRove board
            data = self.mindrove_connection.get_board_data()
            
            if data.shape[1] == 0:
                return

            # Extract the EMG data from the board data using the specified EMG channels
            emg_data = data[self.emg_channels, :]
            # Preserve the SDK timestamp of the last sample, not publishing time
            latest_timestamp = data[self.timestamp_channel, -1]

            # Create a MultiArrayTime message to publish the EMG data
            msg = MultiArrayTime()
            msg.rows = int(emg_data.shape[0])
            msg.cols = int(emg_data.shape[1])
            msg.data = emg_data.flatten().tolist()

            #epoch = float(latest_timestamp)
            stamp = self.get_clock().now().to_msg()
            msg.header.stamp = stamp

            self.raw_emg_publisher.publish(msg)
            self.offset(msg.header.stamp.sec, msg.header.stamp.nanosec)
            self.get_logger().debug(f'Published EMG data from timestamp {latest_timestamp}')
            #self.get_logger().debug(f"Time between collecting EMG Window and ROS gets the data {(now_ns - (msg.header.stamp.sec * 1_000_000_000
            #            + msg.header.stamp.nanosec)) / 1e6:.3f} ms")

        except Exception as e:
            self.get_logger().error(f'Failed to read or publish EMG: {e}')

        line = self.arduinoData.readline()
        while self.arduinoData.in_waiting > 0:
            new_line = self.arduinoData.readline()
            if new_line.endswith(b'\n'):
                line = new_line
        text = line.decode('utf-8', errors='replace').strip()
        if not text:
            return

        try:
            values = [float(x) for x in text.split(',')]
        except ValueError:
            self.get_logger().warning(f"Invalid serial data: {text!r}")
            return
        if len(values) != 8:
            self.get_logger().warning(f"Expected 8 values, got {len(values)}")
            return
    
        msg = IMU()
        q1w = float(values[0])
        q1x = float(values[1])
        q1y = float(values[2])
        q1z = float(values[3])

        q2w = float(values[4])
        q2x = float(values[5])
        q2y = float(values[6])
        q2z = float(values[7])


        R_arm = Rotation.from_quat([q1x,q1y,q1z,q1w])
        R_base = Rotation.from_quat([q2x,q2y,q2z,q2w])
        R_rel = R_base.inv() * R_arm

        # Wait until the DMP has settled, then store the current relative
        # rotation as the zero position (arm must be still in neutral).
        self.sample_count += 1
        if self.R_zero is None:
            if self.sample_count < self.zero_delay:
                return                      # still settling: publish nothing yet
            self.R_zero = R_rel
            self.get_logger().info("Zero position set")

        # Rotation relative to the zero position
        R_rel = self.R_zero.inv() * R_rel        

        q_rel = R_rel.as_quat()
        msg = IMU()
        msg.imu.orientation.x = q_rel[0]
        msg.imu.orientation.y = q_rel[1]
        msg.imu.orientation.z = q_rel[2]
        msg.imu.orientation.w = q_rel[3]

        msg.header.stamp = self.get_clock().now().to_msg()

        self.last_publish = self.get_clock().now()
        self.publisher.publish(msg)

    def offset(self, emg_time_sec, emg_time_nanosec):
        now_ns = self.get_clock().now().nanoseconds
        msg = Float64()
        msg.data = (now_ns - (emg_time_sec * 1e9 + emg_time_nanosec)) / 1e6
        self.offset_publisher.publish(msg)

    def check_publish(self):
            self.elapsed = self.get_clock().now() - self.last_publish
            if self.elapsed.nanoseconds > self.timeout * 1e9:
                self.get_logger().warn("IMU read is not publishing")
    
    def model_path_callback(self, msg):
        """A model is ready, so the exoskeleton is about to be used: set a new zero position"""
        self.R_zero = None            # Forget the zero position from startup
        self.sample_count = 0         # Wait zero_delay samples again before the new zero is set
        self.get_logger().info("Model available. New zero position in about 5 s: keep the arm still in neutral")

    def destroy_node(self):
        """Stop the stream and release the MindRove session before shutting down"""
        if self.mindrove_connection is not None:
            try:
                if self.streaming:
                    self.mindrove_connection.stop_stream()
                self.mindrove_connection.release_session()
                self.get_logger().info('EMG_Read have stopped EMG stream and released MindRove session')
            except Exception as e:
                self.get_logger().error(f'Failed to release MindRove session: {e}')
        self.streaming = False
        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    node = read_sensors()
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



