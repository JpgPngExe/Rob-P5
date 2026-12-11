import rclpy
import numpy as np
from rclpy.node import Node
from interfaces.msg import MultiArray
from time import perf_counter_ns
from std_msgs.msg import Float32


class Feature_extraction(Node):
    def __init__(self):
        super().__init__('Feature_extraction_Node')
        self.declare_parameter("Wamp_threshold", 25)
        self.declare_parameter("ssc_threshold", 114)
        self.declare_parameter("Quality_of_service", 10)
        self.declare_parameter("Processed_EMG_topic", "/exo/processed_EMG")
        self.declare_parameter("Feature_extraction_topic", "/exo/extracted_features")
        
        self.wamp_threshold = self.get_parameter("Wamp_threshold").value
        self.ssc_threshold = self.get_parameter("ssc_threshold").value
        self.qos = self.get_parameter("Quality_of_service").value

        self.data_input = self.get_parameter("Processed_EMG_topic").value
        self.data_output = self.get_parameter("Feature_extraction_topic").value
        
        self.data_subscriber = self.create_subscription(MultiArray, self.data_input, self.emg_callback, 10)
        self.feature_publisher = self.create_publisher(MultiArray, self.data_output, self.qos)
        self.feature_cycle_time_publisher = self.create_publisher(Float32, '/exo/feature_extraction_cycle_time', self.qos)
        self.features = None
        
        self.get_logger().info("Feature Extraction Node Initiated succesfully")
        self.counter = 0
        self.get_logger().info(
            f"WAMP: {self.wamp_threshold}, SSC: {self.ssc_threshold}"
        )

    def restructure_data(self, msg):
        try:
            data = np.reshape(msg.data, (msg.rows, msg.cols))
        except Exception as e:
            self.get_logger().error(f"Failed to reshape data back into {(msg.rows, msg.cols)} matrix")
            self.get_logger().error(f"Messange length: {len(msg.data)}")
            self.get_logger().error(f"Error: {e}")
            raise
        return data

    def prepare_data(self, data):
        try:
            rows = data.shape[0]
            cols = data.shape[1]
            values = data.flatten().tolist()
        except Exception as e:
            self.get_logger().error("Failed to flattten matrix")
            self.get_logger().error(f"Error: {e}")
            raise
        return rows, cols, values
    
    def publish_features(self):
        if self.features is None:
            return
        try:
            rows, cols, data = self.prepare_data(self.features)
        except Exception as e:
            self.get_logger().error(f"Failed to prepare data for publishing")
            self.get_logger().error(f"Error: {e}")
            raise

        msg = MultiArray()
        msg.rows = rows
        msg.cols = cols
        msg.data = data
        msg.counter = self.counter
        try:
            self.feature_publisher.publish(msg)
            self.end = perf_counter_ns()
            self.get_logger().debug(f"Published features with {rows} rows and {cols} columns")
            self.feature_cycle_time_publisher.publish(Float32(data=((self.end - self.start)/1e6)))
        except Exception as e:
            self.get_logger().error("Failed to publish message")
            self.get_logger().error(f"Error: {e}")
            raise
            
    def feature_extraction(self,window):
        #self.get_logger().debug("window shape: " + str(window.shape))
        #features = np.zeros((window.shape[0], 4))
        #for idx, channel in enumerate(window):
        #    try:
        #        mav = np.mean(np.abs(channel)) #Mean absolute value
        #    except Exception as e:
        #        self.get_logger().error(f"Failed to calculate mean absolute value for Channel {idx}")
        #        self.get_logger().error(f"Error: {e}")
        #        raise
        #    #Wilson Amplitude
        #    
        #    try:
        #        wamp = 0
        #        for i in range(len(channel) -1):
        #            if (np.abs(channel[i] - channel[i+1])) > self.wamp_threshold:
        #                wamp +=1
        #    except Exception as e:
        #        self.get_logger().error(f"Failed to calculate Wilson Amplitude for Channel {idx}")
        #        self.get_logger().error(f"Error: {e}")
        #        raise
#
        #    try:
        #        ssc = 0
        #        # Slope sign change
        #        for i in range(1, len(channel) - 1):
        #            if ((channel[i] - channel[i-1]) * (channel[i] - channel[i+1])) >= self.ssc_threshold:
        #                ssc +=1
        #    except Exception as e:
        #        self.get_logger().error(f"Failed to calculate Slope Sign Change for Channel {idx}")
        #        self.get_logger().error(f"Error: {e}")
        #        raise
        #    try:
        #        #wavefrom length
        #        wl = np.sum(np.abs(np.diff(channel)))
        #    except Exception as e:
        #        self.get_logger().error(f"Failed to calucate waveform length for Channel {idx}")
        #        self.get_logger().error(f"Error: {e}")
        #        raise
        #    features[idx] = [mav, wamp, ssc, wl]
        
        abs_data = np.abs(window)
        diff = np.diff(window, axis=1)
        abs_diff = np.abs(diff)  
        mav = np.mean(abs_data, axis=1)
        wamp = np.sum(abs_diff > self.wamp_threshold, axis=1)
        wl = np.sum(abs_diff, axis=1)
        ssc = np.sum((diff[:, :-1] * diff[:, 1:]) < -self.ssc_threshold, axis=1)
        features = np.column_stack((mav, wamp, ssc, wl))
        return features
    
    def emg_callback(self,msg):
        self.start = perf_counter_ns()
        self.get_logger().debug("Message recieved")
        data = self.restructure_data(msg)
        self.counter = msg.counter
        self.features = self.feature_extraction(data)
        self.get_logger().debug("Features extracted")
        self.get_logger().debug("Features shape: " + str(self.features.shape))
        self.publish_features()

def main(args=None):
    rclpy.init(args=args)
    node = Feature_extraction()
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

        
