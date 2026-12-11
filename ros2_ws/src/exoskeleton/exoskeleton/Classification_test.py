import rclpy
import numpy as np
from rclpy.node import Node
from std_msgs.msg import UInt8


class Classification_validation(Node):
    def __init__(self):
        super().__init__('Feature_extraction_Node')

        
        self.timer = self.create_timer(0.05, self.publish_classification_validation)
        self.classification_validation = self.create_publisher(UInt8, '/exo/classification_validation', 10)
        self.get_logger().info("Classification Validation Started")
        self.iteration = 0
        self.current_class = 0
        self.just_moved = False
        self.msg = None

    
    
    def publish_classification_validation(self):
        cycle_pos = self.iteration % 200
        self.msg = UInt8()
        if cycle_pos == 0:
            self.current_class = np.random.randint(2,5)

        if cycle_pos > 100:
            self.msg.data = self.current_class
        else:
            self.msg.data = 0
        
        self.classification_validation.publish(self.msg)
        self.iteration += 1
            
   
def main(args=None):
    rclpy.init(args=args)
    node = Classification_validation()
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

        
