import rclpy
from interfaces.msg import MultiArray, Int8WithCounter
import numpy as np
from rclpy.node import Node
from joblib import load
from time import perf_counter_ns
from std_msgs.msg import Int8, String, Float32
from rclpy.qos import QoSProfile, DurabilityPolicy
import onnxruntime as ort

from skl2onnx import convert_sklearn
from skl2onnx.common.data_types import FloatTensorType

class Classification(Node):
    def __init__(self):
        super().__init__("Classification_Node")
        
        self.declare_parameter("ML_Model", "")
        self.declare_parameter("Quality_of_service", 10)
        self.declare_parameter("Confidence_threshold", 0.7)
        self.declare_parameter("Margin_threshold", 0.1)
        self.declare_parameter("Feature_extraction_topic", "/exo/extracted_features")
        self.declare_parameter("Classification_topic", "/exo/classification")
        self.declare_parameter("Classification_probability_topic", "/exo/classification_probability")
        self.declare_parameter("Model_path_topic", "/exo/model_path")

        # No model until one is loaded. If ML_Model is set in the yaml file, that (earlier) model is used right away.
        # Otherwise the node waits for the training node to publish the path of a new model
        
        # self.model = None
        # if self.get_parameter("ML_Model").value != "":
        #     self.load_model(self.get_parameter("ML_Model").value)


        self.qos = self.get_parameter("Quality_of_service").value
        self.confidence_threshold = self.get_parameter("Confidence_threshold").value
        self.margin_threshold = self.get_parameter("Margin_threshold").value
        self.subscriber_topic = self.get_parameter("Feature_extraction_topic").value
        self.publisher_topic = self.get_parameter("Classification_topic").value
        self.classification_probability_topic = self.get_parameter("Classification_probability_topic").value

        # ONNX stuff

        ### leaving this here for now, it the conversion from sklearn to onnx
        #from skl2onnx import convert_sklearn
        #from skl2onnx.common.data_types import FloatTensorType

        #initial_type = [("input", FloatTensorType([None, N_FEATURES]))]
        #onx = convert_sklearn(joblib.load("model.joblib"), initial_type=initial_type)
        #open("model.onnx", "wb").write(onx.SerializeToString())
        ###

        sess_options = ort.SessionOptions()
        sess_options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL # enables all features, could use a lower setting if still slow

        sess_options.intra_op_num_threads = 1 # how many threads used inside each opperator (documentations word choice)
        sess_options.inter_op_num_threads = 1 # how many threads used between different opperators

        self.get_logger().info(f"Loading ONNX model: {model_path}") # logging
        self.session = ort.InferenceSession(
            str(Path(model_path)),
            sess_options=sess_options,
            providers=["CPUExecutionProvider"],
        )

        self.input_name = self.session.get_inputs()[0].name
        self.output_names = [o.name for o in self.session.get_outputs()]
        expected_features = self.session.get_inputs()[0].shape[1]

                # skl2onnx classifiers conventionally emit two outputs:
        #   [0] -> predicted label (per sample)
        #   [1] -> class probabilities, shape (n_samples, n_classes)
        # Some converters emit them in the other order, and third-party
        # graphs may not follow the convention at all, so identify the
        # probability output by its rank instead of trusting position.
        self.prob_output_idx = None
        self.label_output_idx = None
        for i, out in enumerate(self.session.get_outputs()):
            if len(out.shape) == 2:
                if self.prob_output_idx is None:
                    self.prob_output_idx = i
            elif self.label_output_idx is None:
                self.label_output_idx = i
        if self.prob_output_idx is None:
            self.get_logger().error(
                "No 2-D output found in the ONNX graph; cannot extract "
                "class probabilities. Outputs: "
                f"{[(o.name, o.shape) for o in self.session.get_outputs()]}"
            )
            raise RuntimeError("ONNX model has no probability output")

        self.get_logger().info(
            f"Classification node initialized. Model: {model_path} "
            f"(expects {expected_features} features)"
        )

        self.classification_probability_publisher = self.create_publisher(MultiArray, self.classification_probability_topic, self.qos)
        self.subcriber_ = self.create_subscription(MultiArray, self.subscriber_topic,self.feature_callback, self.qos)
        self.publisher_ = self.create_publisher(Int8WithCounter, self.publisher_topic, self.qos)
        self.publisher_cycle_time = self.create_publisher(Float32, '/exo/classification_cycle_time', self.qos)
        self.get_logger().info(f"Classification node initialized with model: {self.get_parameter('ML_Model').value}")

        # Subscribe to the path of a newly trained model. TRANSIENT_LOCAL must match the training node,
        # so a path that was published before this node started is still received
        model_path_qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.model_path_subscriber = self.create_subscription(
            String, self.get_parameter("Model_path_topic").value, self.model_path_callback, model_path_qos
        )

        self.get_logger().info(f"Classification node initialized with model: {self.get_parameter('ML_Model').value}")

        self.data = None
        self.class_ = -1
        self.counter = 0

    #   def load_model(self, path):
    #       """Load a model from a .pkl file"""
    #       self.model = load(path)
    #       self.get_logger().info(f"Classification model loaded: {path}")
    #
    #   def model_path_callback(self, msg):
    #       """The training node has saved a new model"""
    #       self.load_model(msg.data)

    def restructure_data(self, msg):
        try:
            data = np.reshape(msg.data, (msg.rows, msg.cols))
        except Exception as e:
            self.get_logger().error(f"Failed to reshape data back into {(msg.rows, msg.cols)} matrix")
            self.get_logger().error(f"Messange length: {len(msg.data)}")
            self.get_logger().error(f"Error: {e}")
            raise
        return data
    
    def classification_callback(self):
        msg = Int8WithCounter()
        msg.data = int(self.class_)
        msg.counter = self.counter
        self.publisher_.publish(msg)
        self.end = perf_counter_ns()
        self.get_logger().debug(f"Classification node cycle time: ({((self.end - self.start)/1e6):.3f} ms")
        self.publisher_cycle_time.publish(Float32(data=((self.end - self.start)/1e6)))

    def probability_callback(self, proba):
        msg = MultiArray()
        msg.data = proba.tolist()
        msg.counter = self.counter
        self.classification_probability_publisher.publish(msg)

    def predict(self, flat_data):
        """Run inference and return (class_, proba, margin)."""
        t0 = perf_counter_ns()
        outputs = self.session.run(None, {self.input_name: flat_data})
        t_infer = (perf_counter_ns() - t0) * 1e-3

        proba = np.asarray(outputs[self.prob_output_idx])[0]

        # Resolve the predicted label. The label output (when present) may be
        # an int64 tensor or a string tensor depending on the converter.
        # Falling back to argmax over the probability row is equivalent
        # whenever the label output is absent or unreadable.
        label = None
        if self.label_output_idx is not None:
            raw = outputs[self.label_output_idx][0]
            if isinstance(raw, (bytes, np.bytes_, str, np.str_)):
                label = raw.decode() if isinstance(raw, bytes) else raw
            else:
                label = int(raw)
        if label is None or isinstance(label, str):
            idx = int(np.argmax(proba))
            label = idx  # integer-encoded classes: index == class id
        return label, proba, t_infer

 #   def feature_callback(self, msg):
 #       if self.model is None:
 #           return                      # Nothing to classify with yet (training is not finished)
 #       self.start = perf_counter_ns()
 #       self.data = self.restructure_data(msg)
 #       flat_data = self.data.flatten().reshape(1, -1)
 #       self.get_logger().debug(f"Received features with shape: {self.data.shape}")
 #       self.get_logger().debug(f"Flattened data shape: {flat_data.shape}")
 #       self.counter = msg.counter
 #       try:
 #           
 #           proba = self.model.predict_proba(flat_data)[0]
 #           sorted_probs = np.sort(proba)[::-1]
 #           margin = sorted_probs[0] - sorted_probs[1]
 #           
 #       except Exception as e:
 #           self.get_logger().error(f"ERROR: {e}")
 #           self.get_logger().error("Prediction failed")
 #           self.get_logger().error(f"Data shape {self.data.shape}")
 #           raise
 #       if margin >= self.margin_threshold:
 #           self.class_ = self.model.classes_[np.argmax(proba)]
 #       else:
 #           self.class_ = -1
 #           self.get_logger().warn("Confidence too low, no class selected.")
 #       self.classification_callback()
 #       self.probability_callback(proba)

    def feature_callback(self, msg):
        self.counter = msg.counter
        self.start = perf_counter_ns()

        flat_data = self.restructure_data(msg).flatten().reshape(1, -1)

        try:
            self.class_, proba, t_infer_us = self.predict(flat_data)
        except Exception as e:
            self.get_logger().error(f"Inference failed: {e}")
            self.class_ = -1
            return  # keep the node alive; don't kill rclpy.spin

        # Top-2 margin without a full sort
        top2 = np.partition(proba, -2)[-2:]
        margin = abs(float(top2[0] - top2[1]))

        if margin < self.margin_threshold:
            self.class_ = -1
            self.get_logger().warn("Confidence too low, no class selected.")

        self.classification_callback()
        self.probability_callback(proba)

        self.get_logger().debug(
            f"counter={self.counter} inference={t_infer_us:.0f}us "
            f"class={self.class_} margin={margin:.3f}"
        )

        




def main(args=None):
    rclpy.init(args=args)
    node = Classification()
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

        

