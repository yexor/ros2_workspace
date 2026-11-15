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
        # Stop sinyali
        self.stop_subscription = self.create_subscription(
            Bool, '/stop_signal', self.stop_callback, 10)

        # Komut ve görüntü yayıncıları
        self.publisher_cmd_vel = self.create_publisher(
            Twist, '/autocar/cmd_vel', 10)
        self.publisher_output = self.create_publisher(
            Image, '/entegre_otonom/output', 10)

        # Dönüştürücü ve model
        self.bridge = CvBridge()
        self.model = YOLO('/home/eren/Desktop/last.pt')

        self.stop_signal_received = False

    def camera_callback(self, msg):
        # Stop kontrolü
        if self.stop_signal_received:
            twist = Twist()
            self.publisher_cmd_vel.publish(twist)
            return

        try:
            # Görüntüyü al ve HSV'ye çevir
            frame = self.bridge.imgmsg_to_cv2(msg, 'bgr8')
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

            # Şerit maskeleme
            lower_gray = np.array([0, 0, 60])
            upper_gray = np.array([180, 30, 100])
            mask = cv2.inRange(hsv, lower_gray, upper_gray)

            # Kontur bul ve sıralandır
            contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

            # Varsayılan düz sürüş komutu
            twist = Twist()
            twist.linear.x = 0.3
            twist.angular.z = 0.0

            if len(contours) >= 2:
                # En sol ve en sağ kontur
                contours = sorted(contours, key=lambda x: cv2.boundingRect(x)[0])
                left_contour, right_contour = contours[0], contours[-1]
                m_left, m_right = cv2.moments(left_contour), cv2.moments(right_contour)

                if m_left['m00'] > 0 and m_right['m00'] > 0:
                    cx_left = int(m_left['m10'] / m_left['m00'])
                    cx_right = int(m_right['m10'] / m_right['m00'])
                    cx = (cx_left + cx_right) // 2
                    cy = frame.shape[0] // 2

                    # Şerit çizimi
                    cv2.drawContours(frame, [left_contour], -1, (0, 255, 0), 3)
                    cv2.drawContours(frame, [right_contour], -1, (0, 255, 0), 3)
                    cv2.circle(frame, (cx, cy), 10, (0, 0, 255), -1)

                    # Hata değeri ve komutu güncelle
                    error = cx - (frame.shape[1] // 2)
                    twist.linear.x = 1.2
                    twist.angular.z = -float(error) / 100.0

            # Komutu gönder
            self.publisher_cmd_vel.publish(twist)

            # YOLO trafik işareti algılama (kendi penceresi)
            results = self.model.predict(frame, show=True, device='cuda:0')
            for result in results:
                for box in result.boxes:
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)

            # İşlenmiş görüntüyü yayınla
            self.publisher_output.publish(self.bridge.cv2_to_imgmsg(frame, 'bgr8'))

            # Pencereler: Camera View, Mask, Debug Overlay
            small_frame = cv2.resize(frame, (640, 360))
            cv2.imshow('Camera View', small_frame)
            cv2.imshow('Mask', cv2.resize(mask, (640, 360)))
            cv2.imshow('Debug Overlay', cv2.resize(frame, (640, 360)))
            cv2.waitKey(1)

        except CvBridgeError as e:
            self.get_logger().error(f'Error processing image: {e}')

    def stop_callback(self, msg):
        if msg.data:
            self.stop_signal_received = True
            self.get_logger().info('STOP sinyali alındı! Araç duruyor.')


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

