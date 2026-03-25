from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    params_file = LaunchConfiguration("params_file")
    display_windows = LaunchConfiguration("display_windows")
    use_mock_stream = LaunchConfiguration("use_mock_stream")
    mock_cloud = LaunchConfiguration("mock_cloud")
    debug_mode = LaunchConfiguration("debug_mode")
    log_level = LaunchConfiguration("log_level")

    package_name = "intelligent_security_system"
    shared_debug = {"debug_mode": ParameterValue(debug_mode, value_type=bool)}

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "params_file",
                default_value=PathJoinSubstitution([FindPackageShare(package_name), "config", "params.yaml"]),
                description="Path to the ROS 2 parameter file.",
            ),
            DeclareLaunchArgument("display_windows", default_value="false", description="Enable OpenCV display windows."),
            DeclareLaunchArgument("use_mock_stream", default_value="true", description="Use the synthetic camera source."),
            DeclareLaunchArgument("mock_cloud", default_value="true", description="Persist cloud data locally instead of AWS."),
            DeclareLaunchArgument("debug_mode", default_value="false", description="Enable debug logging for all nodes."),
            DeclareLaunchArgument("log_level", default_value="info", description="ROS log level."),
            Node(
                package=package_name,
                executable="camera_node",
                name="camera_node",
                output="screen",
                parameters=[
                    params_file,
                    shared_debug,
                    {
                        "use_mock_stream": ParameterValue(use_mock_stream, value_type=bool),
                        "display_window": ParameterValue(display_windows, value_type=bool),
                    },
                ],
                arguments=["--ros-args", "--log-level", log_level],
            ),
            Node(
                package=package_name,
                executable="vision_node",
                name="vision_node",
                output="screen",
                parameters=[
                    params_file,
                    shared_debug,
                    {"display_window": ParameterValue(display_windows, value_type=bool)},
                ],
                arguments=["--ros-args", "--log-level", log_level],
            ),
            Node(
                package=package_name,
                executable="processing_node",
                name="processing_node",
                output="screen",
                parameters=[params_file, shared_debug],
                arguments=["--ros-args", "--log-level", log_level],
            ),
            Node(
                package=package_name,
                executable="decision_node",
                name="decision_node",
                output="screen",
                parameters=[params_file, shared_debug],
                arguments=["--ros-args", "--log-level", log_level],
            ),
            Node(
                package=package_name,
                executable="control_node",
                name="control_node",
                output="screen",
                parameters=[params_file, shared_debug],
                arguments=["--ros-args", "--log-level", log_level],
            ),
            Node(
                package=package_name,
                executable="cloud_node",
                name="cloud_node",
                output="screen",
                parameters=[
                    params_file,
                    shared_debug,
                    {"mock_mode": ParameterValue(mock_cloud, value_type=bool)},
                ],
                arguments=["--ros-args", "--log-level", log_level],
            ),
        ]
    )
