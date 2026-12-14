import rclpy
import numpy as np
from rclpy.node import Node
from candle_ros2.msg import MotionCmd
from std_msgs.msg import Float32, Int8, String
from rclpy.qos import QoSProfile, DurabilityPolicy
from interfaces.msg import Int8WithCounter, IMU, MultiArray
from sensor_msgs.msg import JointState
from scipy.spatial.transform import Rotation
from time import perf_counter_ns

class AdmittanceNode(Node):
    def __init__(self):
        super().__init__('Admittance_Node')
        self.declare_parameter("Virtual_mass", 1.0)
        self.declare_parameter("Base_K", 1.0)
        self.declare_parameter("Max_K", 10.0)
        self.declare_parameter("Controller_update_rate", 0.05)
        self.declare_parameter("Range_of_motion", [-100,100])
        self.declare_parameter("Quality_of_service", 10)
        self.declare_parameter("ROM_buffer", 15)
        self.declare_parameter("Factor_coefficient", 0.5)
        self.declare_parameter("Damping_ratio_factor", 20)
        self.declare_parameter("Motor_watcher", "/md/joint_states")
        self.declare_parameter('Gain', 1)

        self.declare_parameter("Motion_command_topic", "/md/motion_command")
        self.declare_parameter("Classification_topic", "/exo/classification")
        self.declare_parameter("IMU_topic", "/exo/raw_IMU")
        self.declare_parameter("EMG_topic", "/exo/processed_EMG")
        self.declare_parameter("Angle_monitor_topic", "/exo/angle_monitor")
        self.declare_parameter("Direction_monitor_topic", "/exo/direction_monitor")
        self.declare_parameter("EMG_RMS_monitor_topic", "/exo/emg_RMS_monitor")
        self.declare_parameter("Model_path_topic", "/exo/model_path")
        

        self.M = self.get_parameter("Virtual_mass").value
        self.base_K = self.get_parameter("Base_K").value
        self.max_K = self.get_parameter("Max_K").value
        self.Ts = self.get_parameter("Controller_update_rate").value
        self.rom = np.deg2rad(self.get_parameter("Range_of_motion").value)
        self.qos = self.get_parameter("Quality_of_service").value
        self.buffer = np.deg2rad(self.get_parameter("ROM_buffer").value)
        self.factor_coefficient = self.get_parameter("Factor_coefficient").value
        self.gain = self.get_parameter("Gain").value

        self.motion_command = self.get_parameter("Motion_command_topic").value
        self.classification_topic = self.get_parameter("Classification_topic").value
        self.imu_topic = self.get_parameter("IMU_topic").value
        self.emg_topic = self.get_parameter("EMG_topic").value
        self.damping_ratio_factor = self.get_parameter("Damping_ratio_factor").value
        self.angle_monitor_topic = self.get_parameter("Angle_monitor_topic").value
        self.direction_monitor_topic = self.get_parameter("Direction_monitor_topic").value
        self.emg_rms_monitor_topic = self.get_parameter("EMG_RMS_monitor_topic").value
        self.model_path_topic = self.get_parameter("Model_path_topic").value
        self.motor_watcher_topic = self.get_parameter("Motor_watcher").value

        self.motor_pos = [-1.3,1.4]
        self.recovery_velocity = 0.5
        self.tau = 0.0
        self.D= 1.0
        self.K = 0.0
        self.theta = 0.0
        self.theta_prev = 0.0
        self.theta_last = 0.0
        self.vel = 0.0
        self.vel_prev = 0.0

        self.direction = 0.0
        self.classification_buffer = {}
        self.imu_buffer = {}
        self.emg_buffer = {}
        self.theta_measured = 0.0
        self.outof_range = False
        self.start = 0.0
        self.stop = 0.0
        self.motor_pos = None

        self.publish_motor_command = self.create_publisher(MotionCmd, self.motion_command, self.qos)
        self.publish_angle = self.create_publisher(Float32, self.angle_monitor_topic, self.qos)
        self.publish_direction = self.create_publisher(Int8, self.direction_monitor_topic, self.qos)
        self.publish_emg_rms = self.create_publisher(Float32, self.emg_rms_monitor_topic, self.qos)
        self.publish_cycle_time = self.create_publisher(Float32, '/exo/admittance_cycle_time', self.qos)
        self.motor_command_publisher = self.create_publisher(Float32, "/exo/motor_command", self.qos)
        
        self.classification_subscriber = self.create_subscription(Int8WithCounter, self.classification_topic, self.classification_callback, self.qos)
        self.imu_subscriber = self.create_subscription(IMU, self.imu_topic, self.imu_callback, self.qos)
        self.processed_emg_subscriber = self.create_subscription(MultiArray, self.emg_topic, self.emg_callback, self.qos)
        self.motor_watcher = self.create_subscription(JointState, self.motor_watcher_topic, self.motor_watcher_callback, self.qos)

        # The node waits until the training node has published the path of a trained model.
        # TRANSIENT_LOCAL must match the training node, so a path published before this node started is still received
        self.model_ready = False
        model_path_qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.model_path_subscriber = self.create_subscription(
            String, self.model_path_topic, self.model_path_callback, model_path_qos
        )

        self.motor_timer = self.create_timer(self.Ts, self.motor_timer_callback)  
        self.get_logger().info("Admittance node initialized")

    def motor_watcher_callback(self, msg):
        if len(msg.position) > 0:
            self.motor_pos = msg.position[0]


    def apply_motor_limits(self, vel):
        if self.motor_pos >= self.motor_pos[1]:
            self.get_logger().warn(f"Motor position limit exceeded: {np.rad2deg(self.motor_pos):.2f} deg, ROM: {np.rad2deg(self.motor_pos_max):.2f}") 
            return -self.recovery_velocity  # Only allow negative velocity
        elif self.motor_pos <= self.motor_pos[0]:
            self.get_logger().warn(f"Motor position limit exceeded: {np.rad2deg(self.motor_pos):.2f} deg, ROM: {np.rad2deg(self.motor_pos_min):.2f}")
            return self.recovery_velocity  # Only allow positive velocity
        if self.theta_measured >= self.rom[1]:
            self.get_logger().warn(f"Joint angle out of range: {np.rad2deg(self.theta_measured):.2f} deg, ROM: {np.rad2deg(self.rom[1]):.2f}")
            return -self.recovery_velocity  # Only allow negative velocity
        elif self.theta_measured <= self.rom[0]:
            self.get_logger().warn(f"Joint angle out of range: {np.rad2deg(self.theta_measured):.2f} deg, ROM: {np.rad2deg(self.rom[0]):.2f}")
            return self.recovery_velocity  # Only allow positive velocity
        return vel  # No limits applied

    def update_parameters(self):
        dist_lower = self.theta_measured - self.rom[0]
        dist_upper = self.rom[1] - self.theta_measured
        if dist_lower < self.buffer:
            x = 1.0 - max(dist_lower, 0.0) / self.buffer
            factor = self.factor_coefficient * (1.0 - np.cos(x * np.pi))
            self.K = self.base_K + (self.max_K - self.base_K) * factor
            self.D= 2 * np.sqrt(self.M * self.K)
        elif dist_upper < self.buffer:
            x = 1.0 - max(dist_upper, 0.0) / self.buffer
            factor = self.factor_coefficient * (1.0 - np.cos(x * np.pi))
            self.K = self.base_K + (self.max_K - self.base_K) * factor
            self.D= 2 * np.sqrt(self.M * self.K)
        else:
            self.K = 0.0
            self.D= self.damping_ratio_factor * self.M
        

    def admittance(self):
        self.theta_last = self.theta_prev
        self.theta_prev = self.theta
        #self.theta = (self.tau * self.Ts**2 + self.theta_prev * (2*self.M + self.D* self.Ts) - self.M * self.theta_last) / (self.M + self.D* self.Ts + self.K * self.Ts**2)
        self.vel = (self.tau * self.Ts + self.M * self.vel_prev - self.K*self.Ts * self.theta_measured) / (self.M + self.D* self.Ts)
        self.vel = np.clip(self.vel, -8.0, 8.0) #Min and max velocity of the motor
        self.theta = self.theta_prev + self.vel * self.Ts #not used
        self.theta = np.clip(self.theta, self.rom[0], self.rom[1]) #not used
        
    def motor_timer_callback(self):
        if not self.model_ready or self.motor_pos is None:
            return                      # No motor commands and no controller update until a model is trained
        self.start = perf_counter_ns()
        self.update_parameters()
        self.admittance()
        self.vel = self.apply_motor_limits(self.vel)
        raw_vel = self.vel
        self.vel_prev = self.vel

#        self.get_logger().info(
#        f"Motor position: {np.rad2deg(self.motor_pos):.2f} deg | "
#        f"Raw velocity: {raw_vel:.3f} rad/s | "
#        f"Command velocity: {self.vel:.3f} rad/s"
#)

        msg = MotionCmd()
        msg.device_ids = [17]
        msg.target_position = [0.0]
        msg.target_torque = [0.0]
        msg.target_velocity = [self.vel]
        self.publish_motor_command.publish(msg)
        self.stop = perf_counter_ns()
        self.get_logger().debug(f"Publishing: {msg}")
        self.get_logger().debug(f"Admittance Node Cycle time {((self.stop - self.start) / 1e6):.3f}")
        self.publish_cycle_time.publish(Float32(data=((self.stop - self.start) / 1e6)))
        self.motor_command_publisher.publish(Float32(data=self.vel))  # Publish the velocity command for monitoring

    def model_path_callback(self, msg):
        """The training node has saved a model, so the controller can start"""
        if not self.model_ready:
            self.get_logger().info("Model available. Admittance controller is now running")
        self.model_ready = True

    def classification_callback(self, msg):
        counter = msg.counter    
        self.classification_buffer[counter] = msg        
        self.check_sync(counter)

    def imu_callback(self, msg):
        counter = msg.counter
        self.imu_buffer[counter] = msg
        self.check_sync(counter)

        return

    def emg_callback(self, msg):
        counter = msg.counter
        self.emg_buffer[counter] = msg
        self.check_sync(counter)

    def restructure_data(self, msg):
            try:
                data = np.reshape(msg.data, (msg.rows, msg.cols))
            except Exception as e:
                self.get_logger().error(f"Failed to reshape data back into {(msg.rows, msg.cols)} matrix")
                self.get_logger().error(f"Messange length: {len(msg.data)}")
                self.get_logger().error(f"Error: {e}")
                raise
            return data

    def check_sync(self, counter):
        if counter in self.imu_buffer and counter in self.classification_buffer and counter in self.emg_buffer:
            
            classification_msg = self.classification_buffer.pop(counter)
            imu_msg = self.imu_buffer.pop(counter)
            emg_msg = self.emg_buffer.pop(counter)

            temp = classification_msg.data
            if temp == 0 or temp == 2:
                self.direction = 1

            elif temp == 1 or temp == 3:
                self.direction = -1

            elif temp == 4 or temp == -1:
                self.direction = 0

            msg = Int8()
            msg.data = self.direction
            self.publish_direction.publish(msg)
            
            q = imu_msg.imu.orientation
            r = Rotation.from_quat([q.x,q.y,q.z,q.w])
            roll = r.as_euler('xyz', degrees=False)[0]
            self.theta_measured = roll
            msg = Float32()
            msg.data = np.rad2deg(roll)
            self.publish_angle.publish(msg)

            emg_data = self.restructure_data(emg_msg)
            msg = Float32()
            intensity = np.mean(np.sqrt(np.mean(emg_data ** 2, axis=1)), axis=0)
            msg.data = intensity
            self.publish_emg_rms.publish(msg)
            self.tau = self.gain * intensity * self.direction #Check the number and change to adjustable gain
            self.get_logger().debug(f"Synced Counter: {counter}, Direction: {self.direction}, Roll: {np.rad2deg(self.theta_measured)} deg, Intensity (RMS): {intensity}")

def main(args=None):
    rclpy.init(args=args)
    node = AdmittanceNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        msg = MotionCmd()
        msg.device_ids = [17]
        msg.target_position = [0.0]
        msg.target_velocity = [0.0]
        msg.target_torque = [0.0]
        node.publish_motor_command.publish(msg)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()

if __name__ == '__main__':
    main()
