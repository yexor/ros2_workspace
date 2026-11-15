#!/usr/bin/env python3
# dashboard_ros2.py
# ROS2 Humble ile çalışan dashboard: aracın hız komutlarını (/autocar/cmd_vel) km/h olarak, pil durumunu ve şarj bilgisini gösterir.

import sys
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from sensor_msgs.msg import BatteryState
from std_msgs.msg import Bool
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer, QPoint
from PyQt5.QtGui import QMouseEvent
import pygame  # Ses için pygame ekledik
import os

# Mevcut arayüz sınıfını SONHAL_copy.py'den içe aktarın
from SONHAL_copy import _DashBoardMain

class Ros2DashboardNode(Node):
    def __init__(self):
        super().__init__('dashboard_node')
        # Hız komutlarını dinle (/autocar/cmd_vel)
        self.create_subscription(
            Twist,
            '/autocar/cmd_vel',
            self.cmd_vel_callback,
            10)
        # Pil durumu
        self.create_subscription(
            BatteryState,
            '/battery_state',
            self.battery_callback,
            10)
        # Şarj durumu
        self.create_subscription(
            Bool,
            '/charging_state',
            self.charging_callback,
            10)
        self.dashboard = None
        self.previous_speed = 0
        self.speed_threshold = 0.5
        self.speed_buffer = []  # Hız değerlerini tamponlamak için
        self.buffer_size = 5    # Tampon boyutu
        self.min_speed_change = 0.2  # Minimum hız değişimi

        # Ses sistemi başlatma
        pygame.mixer.init()
        # Korna sesini yükle
        try:
            self.horn_sound = pygame.mixer.Sound('godfather_horn.wav')
            self.horn_playing = False
            print("Godfather korna sesi yüklendi!")
        except:
            print("HATA: godfather_horn.wav dosyası bulunamadı!")
            print("Lütfen ses dosyasını joystick.py ile aynı dizine koyun.")
            print("Ses dosyasını şu adresten indirebilirsiniz: https://www.soundjay.com/car-sounds-1.html")

    def toggle_horn(self):
        """Korna sesini aç/kapat"""
        if not self.horn_playing:
            self.horn_sound.play(-1)  # Sonsuz döngü
            self.horn_playing = True
        else:
            self.horn_sound.stop()
            self.horn_playing = False

    def cmd_vel_callback(self, msg: Twist):
        # Komut hızını m/s'ten km/h'ye çevir
        raw_speed = abs(msg.linear.x * 3.6)
        
        # Hız değerini tampona ekle
        self.speed_buffer.append(raw_speed)
        if len(self.speed_buffer) > self.buffer_size:
            self.speed_buffer.pop(0)
        
        # Tampondaki değerlerin ortalamasını al
        current_speed = round(sum(self.speed_buffer) / len(self.speed_buffer), 1)
        
        if self.dashboard:
            # Hız değişimini kontrol et
            speed_diff = abs(current_speed - self.previous_speed)
            
            # Sadece belirli bir değişim varsa güncelle
            if speed_diff >= self.min_speed_change:
                # Hızı güncelle
                self.dashboard.dash_board_design_widget.set_speed(int(current_speed))
                
                # Hızlanma ve yavaşlama durumlarını kontrol et
                if current_speed > self.previous_speed:  # Hızlanma
                    self.dashboard.dash_board_design_widget.set_accelerator_state(1)
                    self.dashboard.dash_board_design_widget.set_break_state(0)
                elif current_speed < self.previous_speed:  # Yavaşlama
                    self.dashboard.dash_board_design_widget.set_accelerator_state(0)
                    self.dashboard.dash_board_design_widget.set_break_state(1)
                else:  # Sabit hız
                    self.dashboard.dash_board_design_widget.set_accelerator_state(0)
                    self.dashboard.dash_board_design_widget.set_break_state(0)
                
                # Önceki hızı güncelle
                self.previous_speed = current_speed

    def battery_callback(self, msg: BatteryState):
        perc = int(msg.percentage * 100)
        if self.dashboard:
            self.dashboard.dash_board_design_widget.set_battery(perc)

    def charging_callback(self, msg: Bool):
        if self.dashboard:
            self.dashboard.dash_board_design_widget.set_charge_state(1 if msg.data else 0)

    def __del__(self):
        """Program kapanırken ses sistemini temizle"""
        try:
            pygame.mixer.quit()
        except:
            pass

class CustomDashboard(_DashBoardMain):
    def __init__(self, parent=None, size=(1280, 720), hide_creator_button=False):
        super().__init__(parent, size, hide_creator_button)
        self.ros_node = None  # ROS node referansı

    def set_ros_node(self, node):
        """ROS node referansını ayarla"""
        self.ros_node = node

    def mousePressEvent(self, event: QMouseEvent):
        """Fare tıklama olayını yakala"""
        # Korna simgesinin konumunu kontrol et
        horn_rect = self.dash_board_design_widget.get_horn_rect()
        if horn_rect and horn_rect.contains(event.pos()):
            if self.ros_node:
                self.ros_node.toggle_horn()
        super().mousePressEvent(event)

def main():
    # ROS2 başlat
    rclpy.init()
    node = Ros2DashboardNode()

    # Qt uygulamasını oluştur
    app = QApplication(sys.argv)
    dashboard = CustomDashboard(None, (1280, 720), hide_creator_button=True)
    dashboard.set_ros_node(node)  # ROS node referansını ayarla
    
    # Gerekirse maksimum hız sınırını ayarla
    dashboard.dash_board_design_widget.set_speedometer_range(10)
    dashboard.show()

    # Dashboard referansını düğüme ata
    node.dashboard = dashboard

    # ROS2'yi Qt döngüsüne entegre et
    timer = QTimer()
    timer.timeout.connect(lambda: rclpy.spin_once(node, timeout_sec=0.0))
    timer.start(50)

    # Qt döngüsünü başlat
    exit_code = app.exec()

    # Temizlik
    node.destroy_node()
    rclpy.shutdown()
    sys.exit(exit_code)

if __name__ == '__main__':
    main()