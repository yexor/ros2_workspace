import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import Bool
from geometry_msgs.msg import Twist
from cv_bridge import CvBridge, CvBridgeError
from ultralytics import YOLO
import cv2
import numpy as np

class EntegreOtonomSistem(Node):
    def __init__(self):
        super().__init__('entegre_otonom_sistem')

        # Kameradan görüntü alımı
        self.subscription_cam = self.create_subscription(
            Image, '/cam/image_raw', self.camera_callback, 10)
        # Manuel stop sinyali
        self.stop_subscription = self.create_subscription(
            Bool, '/stop_signal', self.stop_callback, 10)

        # Komut ve görüntü yayıncıları
        self.publisher_cmd_vel = self.create_publisher(
            Twist, '/autocar/cmd_vel', 10)
        self.publisher_output = self.create_publisher(
            Image, '/entegre_otonom/output', 10)

        # Dönüştürücü ve YOLO modeli
        self.bridge = CvBridge()
        self.model = YOLO('/home/eren/Desktop/train9/weights/last.pt')

        # Durum makinesi
        self.state = 'DRIVING'  # veya 'STOPPED'
        # Piksel/mesafe çevirisi (yaklaşık)
        self.meter_to_pixel_ratio = 22
        self.stopping_distance = 1  # metre cinsinden durma eşiği
        self.sensitivity = 0.4  # eşiğin yüzde kaçıyla durma

        self.stop_signal_received = False

    def camera_callback(self, msg):
        try:
            frame = self.bridge.imgmsg_to_cv2(msg, 'bgr8')
        except CvBridgeError as e:
            self.get_logger().error(f'Error converting image: {e}')
            return

        # Manuel stop sinyali kontrolü
        if self.stop_signal_received:
            self.publisher_cmd_vel.publish(Twist())
            return

        # Şerit maskesi
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, np.array([0, 0, 60]), np.array([180, 30, 100]))

        # YOLO trafik lambası algılama: kirmizi ve yesil kontrolü
        red_detected = False
        green_detected = False
        results = self.model.predict(frame, show=False, device='cuda:0')
        effective_threshold = self.stopping_distance * self.sensitivity
        for result in results:
            for box, cls_id in zip(result.boxes.xyxy, result.boxes.cls):
                x1, y1, x2, y2 = map(int, box)
                cls_name = result.names[int(cls_id)].lower()  # 'kirmizi' veya 'yesil'

                # Kutu çizimi
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)

                # Yaklaşık mesafe tahmini
                distance_m = (y2 - y1) / self.meter_to_pixel_ratio

                # Kirmizi ışık ve yakınlık kontrolü
                if cls_name.startswith('kirmizi') and distance_m < effective_threshold:
                    red_detected = True
                # Yeşil ışık algılama
                if cls_name.startswith('yesil'):
                    green_detected = True

        # Durum geçişleri
        if self.state == 'DRIVING' and red_detected:
            self.state = 'STOPPED'
            self.get_logger().info(f'Durma eşiği: {effective_threshold:.2f}m altında kırmızı algılandı → DUR')
        elif self.state == 'STOPPED' and green_detected:
            self.state = 'DRIVING'
            self.get_logger().info('Yeşil algılandı → DEVAM')

        # Komut oluşturma
        twist = Twist()
        if self.state == 'STOPPED':
            twist.linear.x = 0.0
            twist.angular.z = 0.0
        else:
            # Şerit takibi
            contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
            twist.linear.x = 1.2
            twist.angular.z = 0.0

            if len(contours) >= 2:
                contours = sorted(contours, key=lambda c: cv2.boundingRect(c)[0])
                left, right = contours[0], contours[-1]
                m_l, m_r = cv2.moments(left), cv2.moments(right)
                if m_l['m00'] > 0 and m_r['m00'] > 0:
                    cx = int((m_l['m10']/m_l['m00'] + m_r['m10']/m_r['m00'])/2)
                    cy = frame.shape[0] // 2
                    cv2.drawContours(frame, [left], -1, (0,255,0), 3)
                    cv2.drawContours(frame, [right], -1, (0,255,0), 3)
                    cv2.circle(frame, (cx, cy), 10, (0,0,255), -1)
                    err = cx - frame.shape[1] // 2
                    twist.linear.x = 1.8
                    twist.angular.z = -err / 100.0

        # Görüntü pencereleri
        small = cv2.resize(frame, (640, 360))
        cv2.imshow('Camera View', small)
        cv2.imshow('Mask', cv2.resize(mask, (640, 360)))
        cv2.imshow('Debug Overlay', cv2.resize(frame, (640, 360)))
        cv2.waitKey(1)

        # Yayımla
        self.publisher_cmd_vel.publish(twist)
        self.publisher_output.publish(self.bridge.cv2_to_imgmsg(frame, 'bgr8'))

    def stop_callback(self, msg):
        if msg.data:
            self.stop_signal_received = True
            self.get_logger().info('MANUEL STOP sinyali alındı!')


def main(args=None):
    rclpy.init(args=args)
    node = EntegreOtonomSistem()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()
        cv2.destroyAllWindows()

if __name__ == '__main__':
    main()

