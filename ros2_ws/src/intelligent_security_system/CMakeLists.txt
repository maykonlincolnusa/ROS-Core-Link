cmake_minimum_required(VERSION 3.8)
project(intelligent_security_system)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(ament_cmake_python REQUIRED)
find_package(builtin_interfaces REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(std_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/Detection.msg"
  "msg/SecurityEvent.msg"
  "srv/SecurityDecision.srv"
  DEPENDENCIES builtin_interfaces std_msgs
)

ament_python_install_package(${PROJECT_NAME})

install(DIRECTORY launch config
  DESTINATION share/${PROJECT_NAME}
)

install(FILES resource/${PROJECT_NAME}
  DESTINATION share/ament_index/resource_index/packages
)

install(FILES package.xml
  DESTINATION share/${PROJECT_NAME}
)

install(PROGRAMS intelligent_security_system/nodes/camera_node.py
  DESTINATION lib/${PROJECT_NAME}
  RENAME camera_node
)

install(PROGRAMS intelligent_security_system/nodes/vision_node.py
  DESTINATION lib/${PROJECT_NAME}
  RENAME vision_node
)

install(PROGRAMS intelligent_security_system/nodes/processing_node.py
  DESTINATION lib/${PROJECT_NAME}
  RENAME processing_node
)

install(PROGRAMS intelligent_security_system/nodes/decision_node.py
  DESTINATION lib/${PROJECT_NAME}
  RENAME decision_node
)

install(PROGRAMS intelligent_security_system/nodes/control_node.py
  DESTINATION lib/${PROJECT_NAME}
  RENAME control_node
)

install(PROGRAMS intelligent_security_system/nodes/cloud_node.py
  DESTINATION lib/${PROJECT_NAME}
  RENAME cloud_node
)

ament_export_dependencies(rosidl_default_runtime)
ament_package()
