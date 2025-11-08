#!/usr/bin/env python3
"""
Launch file for Ogre Teleop System

Launches motor control, camera, and web teleop nodes with configuration.
"""

import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration


def generate_launch_description():
    """Generate launch description for teleop system."""

    # Get package directory
    package_dir = get_package_share_directory('ogre_teleop')
    config_file = os.path.join(package_dir, 'config', 'robot_params.yaml')

    # Declare launch arguments
    use_config_file = DeclareLaunchArgument(
        'config_file',
        default_value=config_file,
        description='Path to robot configuration YAML file'
    )

    web_port = DeclareLaunchArgument(
        'web_port',
        default_value='8080',
        description='Web interface port'
    )

    max_linear_speed = DeclareLaunchArgument(
        'max_linear_speed',
        default_value='1.0',
        description='Maximum linear speed (m/s)'
    )

    max_angular_speed = DeclareLaunchArgument(
        'max_angular_speed',
        default_value='1.0',
        description='Maximum angular speed (rad/s)'
    )

    # Motor Control Node
    motor_control_node = Node(
        package='ogre_teleop',
        executable='motor_control_node',
        name='motor_control_node',
        output='screen',
        parameters=[
            LaunchConfiguration('config_file'),
            {
                'max_linear_speed': LaunchConfiguration('max_linear_speed'),
                'max_angular_speed': LaunchConfiguration('max_angular_speed'),
            }
        ]
    )

    # Camera Node
    camera_node = Node(
        package='ogre_teleop',
        executable='camera_node',
        name='camera_node',
        output='screen',
        parameters=[LaunchConfiguration('config_file')]
    )

    # Web Teleop Node
    web_teleop_node = Node(
        package='ogre_teleop',
        executable='web_teleop_node',
        name='web_teleop_node',
        output='screen',
        parameters=[
            LaunchConfiguration('config_file'),
            {
                'port': LaunchConfiguration('web_port'),
                'max_linear_speed': LaunchConfiguration('max_linear_speed'),
                'max_angular_speed': LaunchConfiguration('max_angular_speed'),
            }
        ]
    )

    return LaunchDescription([
        use_config_file,
        web_port,
        max_linear_speed,
        max_angular_speed,
        motor_control_node,
        camera_node,
        web_teleop_node,
    ])
