import sys
import termios
import tty
import atexit
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image, LaserScan, NavSatFix
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Twist
from cv_bridge import CvBridge
from ultralytics import YOLO
import cv2
import numpy as np
from pynput import keyboard as kb
import threading
import time
import math
import message_filters

def euler_from_quaternion(quaternion):
    """
    Quaternion'u (w, x, y, z) Euler açılarına (roll, pitch, yaw) çevirir.
    yaw, radyan cinsinden döndürülür.
    """
    x = quaternion.x
    y = quaternion.y
    z = quaternion.z
    w = quaternion.w
    t0 = +2.0 * (w * x + y * z)
    t1 = +1.0 - 2.0 * (x * x + y * y)
    roll_x = math.atan2(t0, t1)
    t2 = +2.0 * (w * y - z * x)
    t2 = +1.0 if t2 > +1.0 else t2
    t2 = -1.0 if t2 < -1.0 else t2
    pitch_y = math.asin(t2)
    t3 = +2.0 * (w * z + x * y)
    t4 = +1.0 - 2.0 * (y * y + z * z)
    yaw_z = math.atan2(t3, t4)
    return roll_x, pitch_y, yaw_z

class ManualControlNode(Node):
    def __init__(self):
        super().__init__('autonomous_node')

        # --- TERMİNAL ECHO MODUNU KAPAT ---
        self.fd = sys.stdin.fileno()
        self.old_term = termios.tcgetattr(self.fd)
        new_term = termios.tcgetattr(self.fd)
        # Sadece echo'yu kapatmak için:
        new_term[3] &= ~termios.ECHO
        # Eğer canonical modu da kapatmak isterseniz aşağıdaki satırı kullanın:
        # new_term[3] &= ~(termios.ECHO | termios.ICANON)
        termios.tcsetattr(self.fd, termios.TCSADRAIN, new_term)
        # Program sonlandığında eski ayarları geri yükle
        atexit.register(lambda: termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old_term))

        # Yayıncılar
        self.publisher_cmd_vel = self.create_publisher(Twist, '/autocar/cmd_vel', 10)
        self.publisher_output = self.create_publisher(Image, '/entegre_otonom/output', 10)

        # Senkronize Kamera Aboneleri
        self.image_sub = message_filters.Subscriber(self, Image, '/cam/camera_color/image_raw')
        self.depth_sub = message_filters.Subscriber(self, Image, '/cam/camera_depth/depth/image_raw')
        self.ts = message_filters.ApproximateTimeSynchronizer(
            [self.image_sub, self.depth_sub], queue_size=10, slop=0.1)
        self.ts.registerCallback(self.synchronized_callback)
        
        # Diğer Aboneler
        self.create_subscription(LaserScan, '/scan', self.lidar_callback, 10)
        self.gps_sub = self.create_subscription(NavSatFix, "/gps/data", self.gps_callback, 10)
        self.ekf_sub = self.create_subscription(Odometry, "/odometry/filtered", self.filtered_odom_callback, 10)

        self.bridge = CvBridge()
        self.model = YOLO('/home/eren/Desktop/best.pt')

        # Kontrol değişkenleri
        self.linear_vel = 0.0
        self.angular_vel = 0.0
        self.key_states = set()
        self.key_lock = threading.Lock()

        # Sensör ve Lokalizasyon Verileri
        self.closest_obstacle_distance = 999.0
        self.detected_objects_info = "Yok"
        self.distance_from_lane_center = "Hesaplanamadi"
        self.raw_x, self.raw_y = 0.0, 0.0
        self.filtered_x, self.filtered_y, self.filtered_yaw = 0.0, 0.0, 0.0

        # GPS Orijin
        self.orijin_enlem = 41.0151
        self.orijin_boylam = 28.9795

        # Klavye dinleyici başlat
        threading.Thread(target=self.keyboard_listener, daemon=True).start()

        # Döngüler
        self.timer = self.create_timer(0.1, self.control_loop)
        self.log_timer = self.create_timer(0.5, self.publish_combined_log)
        self.angular_deceleration_rate = 0.27
    
    def enlem_boylam_donustur(self, anlik_enlem, anlik_boylam, orijin_enlem, orijin_boylam):
        METRE_PER_DERECE_ENLEM = 111132.954
        orijin_enlem_rad = math.radians(orijin_enlem)
        metre_per_derece_boylam = 111320.0 * math.cos(orijin_enlem_rad)
        fark_enlem = anlik_enlem - orijin_enlem
        fark_boylam = anlik_boylam - orijin_boylam
        y_metre = -(fark_enlem * METRE_PER_DERECE_ENLEM)
        x_metre = -(fark_boylam * metre_per_derece_boylam)
        return x_metre, y_metre

    def keyboard_listener(self):
        def on_press(key):
            try:
                if key.char.lower() in ['w', 'a', 's', 'd']:
                    with self.key_lock:
                        self.key_states.add(key.char.lower())
            except AttributeError:
                pass
        def on_release(key):
            try:
                with self.key_lock:
                    if key.char.lower() in self.key_states:
                        self.key_states.remove(key.char.lower())
            except AttributeError:
                pass
        with kb.Listener(on_press=on_press, on_release=on_release) as listener:
            listener.join()

    def control_loop(self):
        twist = Twist()
        with self.key_lock:
            current_keys = self.key_states.copy()

        if 'w' in current_keys: self.linear_vel = 1.5
        elif 's' in current_keys: self.linear_vel = -1.0
        else: self.linear_vel = 0.0
        
        target_angular_vel = 0.0
        if 'a' in current_keys: target_angular_vel = 1.0
        elif 'd' in current_keys: target_angular_vel = -1.0
        
        if self.angular_vel < target_angular_vel:
            self.angular_vel = min(target_angular_vel, self.angular_vel + self.angular_deceleration_rate)
        elif self.angular_vel > target_angular_vel:
            self.angular_vel = max(target_angular_vel, self.angular_vel - self.angular_deceleration_rate)
        
        if abs(self.angular_vel) < self.angular_deceleration_rate / 2.0:
            self.angular_vel = 0.0
            
        twist.linear.x = self.linear_vel
        twist.angular.z = self.angular_vel
        self.publisher_cmd_vel.publish(twist)

    def gps_callback(self, msg):
        self.raw_x, self.raw_y = self.enlem_boylam_donustur(msg.latitude, msg.longitude, self.orijin_enlem, self.orijin_boylam)

    def filtered_odom_callback(self, msg):
        self.filtered_x = msg.pose.pose.position.x
        self.filtered_y = msg.pose.pose.position.y
        orientation_q = msg.pose.pose.orientation
        _, _, self.filtered_yaw = euler_from_quaternion(orientation_q)
        
    def synchronized_callback(self, color_msg, depth_msg):
        try:
            frame = self.bridge.imgmsg_to_cv2(color_msg, 'bgr8')
            depth_image = self.bridge.imgmsg_to_cv2(depth_msg, desired_encoding='32FC1')
        except Exception as e:
            self.get_logger().error(f"Görüntü çevirme hatası: {e}")
            return

        results = self.model.predict(frame, show=False, device='cpu', verbose=False)
        detected_objects_list = []
        for result in results:
            for box, cls_id, conf in zip(result.boxes.xyxy, result.boxes.cls, result.boxes.conf):
                x1, y1, x2, y2 = map(int, box)
                center_x, center_y = (x1 + x2) // 2, (y1 + y2) // 2
                object_distance = 0.0
                try:
                    distance = depth_image[center_y, center_x]
                    if not np.isnan(distance) and not np.isinf(distance):
                        object_distance = distance
                except IndexError:
                    pass
                name = result.names[int(cls_id)].lower()
                label = f"{name} {float(conf):.2f} ({object_distance:.2f}m)"
                detected_objects_list.append(f"{name}({object_distance:.2f}m)")
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                cv2.putText(frame, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        self.detected_objects_info = ", ".join(detected_objects_list) if detected_objects_list else "Yok"
        
        height, width = frame.shape[:2]
        mask = np.zeros_like(frame[:, :, 0])
        polygon = np.array([[(0, height), (0, int(height * 0.6)), (width, int(height * 0.6)), (width, height)]], dtype=np.int32)
        cv2.fillPoly(mask, polygon, 255)
        roi = cv2.bitwise_and(frame, frame, mask=mask)
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(blur, 50, 150)
        lines = cv2.HoughLinesP(edges, 1, np.pi / 180, 50, minLineLength=50, maxLineGap=150)
        left_lane_lines, right_lane_lines = [], []
        if lines is not None:
            for line in lines:
                x1, y1, x2, y2 = line[0]
                slope = (y2 - y1) / (x2 - x1) if (x2 - x1) != 0 else np.inf
                if slope < -0.1:
                    left_lane_lines.append(line)
                elif slope > 0.1:
                    right_lane_lines.append(line)
                cv2.line(frame, (x1, y1), (x2, y2), (0, 0, 255), 3)
        left_lane_pos, right_lane_pos = None, None
        if left_lane_lines:
            left_x_coords = np.array([line[0][0::2] for line in left_lane_lines]).flatten()
            left_lane_pos = int(np.mean(left_x_coords))
            cv2.circle(frame, (left_lane_pos, int(height * 0.8)), 10, (255, 0, 0), -1)
        if right_lane_lines:
            right_x_coords = np.array([line[0][0::2] for line in right_lane_lines]).flatten()
            right_lane_pos = int(np.mean(right_x_coords))
            cv2.circle(frame, (right_lane_pos, int(height * 0.8)), 10, (0, 0, 255), -1)
        if left_lane_pos is not None and right_lane_pos is not None:
            lane_center = (left_lane_pos + right_lane_pos) // 2
            car_center = width // 2
            self.distance_from_lane_center = f"{car_center - lane_center} piksel"
            cv2.circle(frame, (lane_center, int(height * 0.8)), 10, (0, 255, 255), -1)
            cv2.line(frame, (car_center, height), (lane_center, int(height * 0.8)), (255, 255, 0), 2)
        else:
            self.distance_from_lane_center = "Hesaplanamadi"

        small = cv2.resize(frame, (640, 360))
        cv2.imshow('Camera View', small)
        cv2.waitKey(1)
        self.publisher_output.publish(self.bridge.cv2_to_imgmsg(frame, 'bgr8'))

    def lidar_callback(self, msg):
        valid = [r for r in msg.ranges if not np.isnan(r) and not np.isinf(r)]
        self.closest_obstacle_distance = min(valid) if valid else 999.0

    def publish_combined_log(self):
        obstacle_status = f"Engel({self.closest_obstacle_distance:.2f}m)" if self.closest_obstacle_distance < 5.0 else "Engel Yok"
        
        log_message = (
            f"YOLO: {self.detected_objects_info} | "
            f"Lidar: {obstacle_status} | \n"
            f"Şerit Uzaklığı: {self.distance_from_lane_center} | "
            f"Ham Konum(x,y): ({self.raw_x:.2f}, {self.raw_y:.2f}) | "
            f"Filtreli Konum(x,y,yaw): ({self.filtered_x:.2f}, {self.filtered_y:.2f}, {math.degrees(self.filtered_yaw):.1f}°)"
        )
        self.get_logger().info(log_message)

def main(args=None):
    rclpy.init(args=args)
    node = ManualControlNode()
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
