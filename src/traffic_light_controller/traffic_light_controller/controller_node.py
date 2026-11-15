import rclpy
from rclpy.node import Node
from gazebo_msgs.srv import SetLightProperties
from std_msgs.msg import ColorRGBA

class TrafficLightController(Node):
    def __init__(self):
        super().__init__('traffic_light_controller')
        # Servis istemcisi
        self.cli = self.create_client(SetLightProperties, '/gazebo/set_light_properties')
        # 5 saniyede bir callback
        self.timer = self.create_timer(5.0, self.timer_callback)
        self.state = 0
        self.get_logger().info('TrafficLightController başlatıldı.')

    def timer_callback(self):
        if not self.cli.wait_for_service(timeout_sec=1.0):
            self.get_logger().warn('SetLightProperties servisi bekleniyor...')
            return

        req = SetLightProperties.Request()

        # Model içindeki light isimleri: traffic_light::red_light, ::yellow_light, ::green_light
        if self.state == 0:
            req.light_name = 'traffic_light::red_light'
            req.diffuse = ColorRGBA(r=1.0, g=0.0, b=0.0, a=1.0)
        elif self.state == 1:
            req.light_name = 'traffic_light::yellow_light'
            req.diffuse = ColorRGBA(r=1.0, g=1.0, b=0.0, a=1.0)
        else:
            req.light_name = 'traffic_light::green_light'
            req.diffuse = ColorRGBA(r=0.0, g=1.0, b=0.0, a=1.0)

        # Geçiş tamam, sıradaki renk
        self.cli.call_async(req)
        self.get_logger().info(f'Light {req.light_name} set to {req.diffuse.r},{req.diffuse.g},{req.diffuse.b}')
        self.state = (self.state + 1) % 3

def main(args=None):
    rclpy.init(args=args)
    node = TrafficLightController()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()

