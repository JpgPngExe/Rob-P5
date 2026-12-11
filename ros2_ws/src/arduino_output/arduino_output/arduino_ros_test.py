import rclpy
from rclpy.node import Node
from interfaces.msg import IMU, MultiArrayTime
import serial
from builtin_interfaces.msg import Time
import math, time
import numpy as np
from scipy.spatial.transform import Rotation
from std_msgs.msg import Float32, String
from rclpy.qos import QoSProfile, DurabilityPolicy

class SerialPublisher(Node):
    def __init__(self):
        super().__init__("arduino_output")
        try:
        #    self.arduinoData = serial.Serial('/dev/ttyACM0',115200,)
            self.get_logger().info("Connected to ESP32 on /dev/ttyACM0")
        except serial.SerialException:
            try:
        #        self.arduinoData = serial.Serial('/dev/ttyACM1',115200,)
                self.get_logger().info("Connected to ESP32 on /dev/ttyACM1")
            except serial.SerialException as e:
                self.get_logger().error(f"Failed to connect ESP32: {e}")
        #        raise


        self.declare_parameter("Timer_period", 0.05)
        self.declare_parameter("IMU_topic", '/imu/raw_imu')
        self.declare_parameter("Quality_of_service", 10)
        self.declare_parameter("Model_path_topic", "/exo/model_path")
        self.declare_parameter("Timeout", 5)

        self.timer_period = self.get_parameter("Timer_period").value
        self.imu_topic = self.get_parameter("IMU_topic").value
        self.qos = self.get_parameter("Quality_of_service").value
        self.model_path_topic = self.get_parameter("Model_path_topic").value
        self.timeout = self.get_parameter("Timeout")
        self.last_publish = self.get_clock().now()
        self.elapsed = 0.0
        # Create publisher for arduino output
        self.publisher = self.create_publisher(IMU, self.imu_topic, self.qos)
        self.timer = self.create_timer(self.timer_period, self.timer_callback)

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

        self.check_timer = self.create_timer(1, self.check_publish)

    def check_publish(self):
        self.elapsed = self.get_clock().now() - self.last_publish
        if self.elapsed > self.timeout:
            self.get_logger().warn("IMU read is not publishing")

    def model_path_callback(self, msg):
        """A model is ready, so the exoskeleton is about to be used: set a new zero position"""
        self.R_zero = None            # Forget the zero position from startup
        self.sample_count = 0         # Wait zero_delay samples again before the new zero is set
        self.get_logger().info("Model available. New zero position in about 5 s: keep the arm still in neutral")

    def timer_callback(self):
        #now_ns = self.get_clock().now().nanoseconds
        #line = self.arduinoData.readline()
        #while self.arduinoData.in_waiting > 0:
        #    new_line = self.arduinoData.readline()
        #    if new_line.endswith(b'\n'):
        #        line = new_line
        #text = line.decode('utf-8', errors='replace').strip()
        #if not text:
        #    return

#        try:
 #           values = [float(x) for x in text.split(',')]
  #      except ValueError:
   #         self.get_logger().warning(f"Invalid serial data: {text!r}")
    #        return
     #   if len(values) != 8:
      #      self.get_logger().warning(f"Expected 8 values, got {len(values)}")
       #     return
    
        msg = IMU()
        #q1w = float(values[0])
        #q1x = float(values[1])
        #q1y = float(values[2])
        #q1z = float(values[3])

        #q2w = float(values[4])
        #q2x = float(values[5])
        #q2y = float(values[6])
       # q2z = float(values[7])


        #R_arm = Rotation.from_quat([q1x,q1y,q1z,q1w])
        #R_base = Rotation.from_quat([q2x,q2y,q2z,q2w])
        #R_rel = R_base.inv() * R_arm

        # Wait until the DMP has settled, then store the current relative
        # rotation as the zero position (arm must be still in neutral).
        #self.sample_count += 1
        #if self.R_zero is None:
        #    if self.sample_count < self.zero_delay:
        #        return                      # still settling: publish nothing yet
        #    self.R_zero = R_rel
        #    self.get_logger().info("Zero position set")

        # Rotation relative to the zero position
        #R_rel = self.R_zero.inv() * R_rel        

        #q_rel = R_rel.as_quat()
        #msg = IMU()
        #msg.imu.orientation.x = q_rel[0]
        #msg.imu.orientation.y = q_rel[1]
        #msg.imu.orientation.z = q_rel[2]
        #msg.imu.orientation.w = q_rel[3]

        #msg.header.stamp = self.get_clock().now().to_msg()

        #elapsed_time = (self.get_clock().now().nanoseconds - self.start_time) / 1e9  # Convert to seconds
        #epoch = float(values[5]) / 1e9 # convert to seconds
        #epoch = epoch + (0.00915) * elapsed_time / 1e3  # Adjust for drift
        #stamp = Time()
        #stamp.sec = math.floor(epoch)
        #stamp.nanosec = math.floor((epoch - stamp.sec) * 1e9)
        #msg.header.stamp = stamp
        #base = Float32()
        #base.data = np.rad2deg(R_base.as_euler('xyz', degrees=False)[0])
        #arm = Float32()
        #arm.data = np.rad2deg(R_arm.as_euler('xyz', degrees=False)[0])
        msg = IMU()
        msg.imu.orientation.x = 0.0
        msg.imu.orientation.y = 0.0
        msg.imu.orientation.z = 0.0
        msg.imu.orientation.w = 1.0
        msg.imu.angular_velocity.x = 0.0
        msg.imu.angular_velocity.y = 0.0
        msg.imu.angular_velocity.z = 1.0
        msg.imu.linear_acceleration.x = 0.0
        msg.imu.linear_acceleration.y = -9.81
        msg.imu.linear_acceleration.z = 0.0
        msg.header.stamp = self.get_clock().now().to_msg()
        

        # base = Float32()
        # base.data = np.rad2deg(R_base.as_euler('xyz', degrees=False)[0])
        # arm = Float32()
        # arm.data = np.rad2deg(R_arm.as_euler('xyz', degrees=False)[0])
        self.last_publish = self.get_clock().now()
        self.publisher.publish(msg)


       
        #self.raw_imu_arm_pub.publish(arm)
        #self.raw_imu_base_pub.publish(base)
       


def main(args=None):
    rclpy.init(args=args)
    node = SerialPublisher()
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
