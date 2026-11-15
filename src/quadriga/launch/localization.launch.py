# localization.launch.py
# Bu launch dosyası, hem GPS'i lokal konuma çeviren navsat_transform_node'u
# hem de tüm sensörleri birleştiren ekf_filter_node'u çalıştırır.

import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node

def generate_launch_description():
    # Paketinizin adını doğru yazdığınızdan emin olun
    pkg_name = 'quadriga'
    
    # --- 1. Düğüm: navsat_transform_node (GPS -> Lokal Konum) ---
    # Bu düğüm, global enlem/boylam verisini alır ve aracın lokal haritadaki
    # (x,y) pozisyonuna çevirir. Çıktısını /odometry/gps topic'ine basar.
    
    # navsat_transform_node için daha önce oluşturduğumuz config dosyasının yolu
    # EĞER BU DOSYANIZ YOKSA VEYA FARKLI BİR İSİMDEYSE GÜNCELLEYİN
    navsat_config_path = os.path.join(
        get_package_share_directory(pkg_name),
        'config',
        'navsat_transform.yaml' 
    )

    navsat_transform_node = Node(
        package='robot_localization',
        executable='navsat_transform_node',
        name='navsat_transform_node',
        output='screen',
        parameters=[navsat_config_path],
        remappings=[
            # Girdi: GPS verisi
            ('/gps/fix', '/gps/data'),
            # Girdi: Tekerlek Odometrisi (Yönelim için)
            ('/odom', '/autocar/odom'),
            # Girdi: IMU verisi (Yönelim için alternatif, şu anki config'de kullanılmıyor)
            ('/imu', '/imu/data'),
            # Çıktı: GPS'ten çevrilen lokal odometri
            ('/odometry/gps', '/odometry/gps')
        ]
    )

    # --- 2. Düğüm: ekf_filter_node (Sensör Füzyonu) ---
    # Bu düğüm, tekerlek odometrisi, GPS'ten gelen lokal konum ve IMU verisini
    # bir Kalman filtresinden geçirerek birleştirir.
    # Sonuç olarak, çok daha hassas ve kararlı bir konum tahmini üretir.
    # Çıktısını /odometry/filtered topic'ine basar.
    
    # ekf.yaml dosyasının yolu
    ekf_config_path = os.path.join(
        get_package_share_directory(pkg_name),
        'config',
        'ekf.yaml'
    )

    ekf_filter_node = Node(
        package='robot_localization',
        executable='ekf_node',
        name='ekf_filter_node',
        output='screen',
        parameters=[ekf_config_path],
        remappings=[
            # Çıktı: Filtrelenmiş, nihai konum tahmini
            ('/odometry/filtered', '/odometry/filtered')
        ]
    )

    # Her iki düğümü de başlatmak için LaunchDescription'a ekle
    return LaunchDescription([
        navsat_transform_node,
        ekf_filter_node
    ])
