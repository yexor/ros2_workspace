cmake_minimum_required(VERSION 3.8)
project(quadriga)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# find dependencies
find_package(ament_cmake REQUIRED)
find_package(std_msgs REQUIRED)
find_package(rclpy REQUIRED)
find_package(rclcpp REQUIRED)

add_executable(alpha src/alpha.cpp)
target_include_directories(alpha PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>)
target_compile_features(alpha PUBLIC c_std_99 cxx_std_17)  # Require C99 and C++17
ament_target_dependencies(
  alpha
  "std_msgs"
  "rclpy"
  "rclcpp"
)

install(DIRECTORY launch models worlds config 
  DESTINATION share/${PROJECT_NAME})

install(TARGETS alpha
  DESTINATION lib/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  # the following line skips the linter which checks for copyrights
  # comment the line when a copyright and license is added to all source files
  set(ament_cmake_copyright_FOUND TRUE)
  # the following line skips cpplint (only works in a git repo)
  # comment the line when this package is in a git repo and when
  # a copyright and license is added to all source files
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()

install(PROGRAMS
  scripts/traffic_light_node.py
  DESTINATION lib/${PROJECT_NAME}
)

