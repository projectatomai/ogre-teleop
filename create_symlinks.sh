#!/bin/bash
# Post-install script to create symlinks for ROS2 launch compatibility

INSTALL_DIR="/home/jetson/ros2_ws/install/ogre_teleop"

# Create lib/ogre_teleop directory if it doesn't exist
mkdir -p "${INSTALL_DIR}/lib/ogre_teleop"

# Create symlinks from lib/ogre_teleop to bin executables
cd "${INSTALL_DIR}/lib/ogre_teleop"
ln -sf ../../bin/motor_control_node motor_control_node
ln -sf ../../bin/camera_node camera_node
ln -sf ../../bin/web_teleop_node web_teleop_node

echo "Symlinks created successfully in ${INSTALL_DIR}/lib/ogre_teleop/"
