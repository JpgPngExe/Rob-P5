import rclpy
from rclpy.node import Node
from message_filters import Subscriber, ApproximateTimeSynchronizer
from interfaces.msg import MultiArrayTime, MultiArray, IMU

class Time_synchronizer(Node):
    def __init__(self):
        super().__init__("Time_synchronizer")
        self.declare_parameter("Quality_of_service", 10)
        self.declare_parameter("Queue_size", 2)
        self.declare_parameter("Max_delay", 0.01)
        self.declare_parameter("Synced_EMG_topic", "/exo/synced_EMG")
        self.declare_parameter("Synced_IMU_topic", "/exo/synced_IMU")
        self.declare_parameter("Raw_EMG_topic", "/exo/raw_EMG")
        self.declare_parameter("Raw_IMU_topic", "/imu/raw_imu")
        
        self.qos = self.get_parameter("Quality_of_service").value
        self.queue_size = self.get_parameter("Queue_size").value
        self.max_delay = self.get_parameter("Max_delay").value
        self.EMG_publisher_path = self.get_parameter("Synced_EMG_topic").value
        self.IMU_publisher_path = self.get_parameter("Synced_IMU_topic").value
        self.EMG_subsriber_path = self.get_parameter("Raw_EMG_topic").value
        self.IMU_subsriber_path = self.get_parameter("Raw_IMU_topic").value
    
        self.EMG_pub = self.create_publisher(MultiArray, self.EMG_publisher_path, self.qos)
        self.IMU_pub = self.create_publisher(IMU, self.IMU_publisher_path, self.qos)
        self.EMG_sub = Subscriber(self, MultiArrayTime, self.EMG_subsriber_path, self.qos)
        self.IMU_sub = Subscriber(self, IMU, self.IMU_subsriber_path, self.qos)

        self.time_sync = ApproximateTimeSynchronizer([self.EMG_sub, self.IMU_sub], self.queue_size, self.max_delay)
        self.time_sync.registerCallback(self.SyncCallback)
        self.counter = 0
        self.get_logger().info("Time Synchronizer node initialized")

    def SyncCallback(self, emg, imu):
        emg_msg = MultiArray()
        emg_msg.data = emg.data
        emg_msg.cols = emg.cols
        emg_msg.rows = emg.rows
        emg_msg.counter = self.counter

        imu_msg = IMU()
        imu_msg.imu = imu.imu
        imu_msg.counter = self.counter

        self.EMG_pub.publish(emg_msg)
        self.IMU_pub.publish(imu_msg)
        self.counter += 1



def main(args=None):
    rclpy.init(args=args)
    node = Time_synchronizer()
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





