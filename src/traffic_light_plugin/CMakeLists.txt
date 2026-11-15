# CMakeLists.txt
cmake_minimum_required(VERSION 3.8)
project(traffic_light_plugin)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# ament ve ROS 2 bağımlılıkları
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(gazebo_ros REQUIRED)

# Gazebo ve Ignition Math
find_package(gazebo REQUIRED)
find_package(ignition-math6 REQUIRED)

# Plugin kütüphanesini oluştur
add_library(${PROJECT_NAME} SHARED
  src/traffic_light_plugin.cpp
)

# Bağımlılıkları bağla
ament_target_dependencies(${PROJECT_NAME}
  rclcpp
  gazebo_ros
  ignition-math6
)

# Gazebo kütüphanelerini linkle
target_link_libraries(${PROJECT_NAME}
  ${GAZEBO_LIBRARIES}
)

# Kurulum (install)
install(TARGETS ${PROJECT_NAME}
  LIBRARY DESTINATION lib
)

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
