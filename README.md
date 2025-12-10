# Ogre Teleop

Web-based teleoperation system for Project Ogre mecanum drive robot with live camera streaming.

## Overview

ROS2 package providing real-time keyboard-based control via web interface for a 4-wheel mecanum drive robot with camera feed.

**Features:**
- Omnidirectional mecanum drive control
- Live hardware-accelerated camera streaming
- Web-based interface (keyboard controls)
- Multiple safety layers (watchdog, emergency stop, disconnect handling)
- Low-latency WebSocket communication
- Fully configurable via YAML

## Hardware

**Platform:** NVIDIA Jetson Orin Nano

**Robot Configuration:**
- **Drive:** 4-wheel mecanum (X-configuration)
- **Motor Control:** PCA9685 PWM controller (I2C Bus 7, 0x40)
- **Motor Drivers:** BTS7960 H-bridge drivers
- **Camera:** IMX477 (1920x1080 @ 30 FPS via NVIDIA Argus)

**Motor Layout:**
```
  M4 (FL)  ----  M1 (FR)
     |            |
     |            |
  M3 (RL)  ----  M2 (RR)
```

## Quick Start

### Installation

```bash
# 1. Clone repository
cd ~/ros2_ws/src
git clone git@github.com:protomota/ogre_teleop.git

# 2. Install dependencies
cd ogre_teleop
pip3 install -r requirements.txt

# 3. Build package
cd ~/ros2_ws
colcon build --packages-select ogre_teleop --symlink-install
bash src/ogre_teleop/create_symlinks.sh
source install/setup.bash
```

### Launch

```bash
source ~/ros2_ws/install/setup.bash
ros2 launch ogre_teleop web_teleop.launch.py
```

**Access web interface:** `http://<jetson-ip>:8080`

⚠️ **SAFETY:** Test with robot on blocks (wheels off ground) first!

## Keyboard Controls

**Movement:**
- **W / ↑** - Forward
- **S / ↓** - Backward
- **A / ←** - Rotate left (CCW)
- **D / →** - Rotate right (CW)
- **Q** - Strafe left
- **E** - Strafe right

**Speed:**
- **1-5** - Speed 20%-100%
- Slider - Fine control

**Safety:**
- **SPACE** - Emergency stop

**Mecanum Features:**
- Combine keys for diagonal movement (e.g., W+Q = forward-left)
- Strafe without rotating
- Rotate in place

## Architecture

### ROS2 Nodes

1. **motor_control_node** - Subscribes to `/cmd_vel`, controls motors via mecanum kinematics
2. **camera_node** - Publishes compressed camera images to `/camera/image_raw/compressed`
3. **web_teleop_node** - Flask server with WebSocket for keyboard control and camera streaming

### Topics

- `/cmd_vel` (geometry_msgs/Twist) - Velocity commands
- `/camera/image_raw/compressed` (sensor_msgs/CompressedImage) - Camera feed
- `/motor_speeds` (std_msgs/Float32MultiArray) - Motor speeds (debugging)

### Mecanum Kinematics

X-configuration mecanum drive:

```
Given velocity (Vx, Vy, Vθ):
  M4 (FL) = Vx + Vy + Vθ
  M1 (FR) = Vx - Vy - Vθ
  M3 (RL) = Vx - Vy + Vθ
  M2 (RR) = Vx + Vy - Vθ
```

Where:
- Vx = linear.x (forward/backward)
- Vy = linear.y (strafe left/right)
- Vθ = angular.z (rotation)

Speeds are normalized to [-1, 1] while maintaining direction ratios.

## Configuration

Edit `config/robot_params.yaml`:

```yaml
motor_control_node:
  ros__parameters:
    i2c_address: 0x40
    pwm_frequency: 1000
    max_linear_speed: 1.0
    max_angular_speed: 1.0
    watchdog_timeout: 1.0

camera_node:
  ros__parameters:
    width: 1920
    height: 1080
    framerate: 30
    jpeg_quality: 80

web_teleop_node:
  ros__parameters:
    port: 8080
    base_speed: 0.5
```

## Launch Parameters

```bash
# Change web port
ros2 launch ogre_teleop web_teleop.launch.py web_port:=9090

# Limit speeds
ros2 launch ogre_teleop web_teleop.launch.py max_linear_speed:=0.5

# Custom config
ros2 launch ogre_teleop web_teleop.launch.py config_file:=/path/to/config.yaml
```

## Safety Features

1. **Watchdog Timer** - Stops motors if no command received for 1 second
2. **Emergency Stop** - Spacebar or button instantly stops all motors
3. **Window Blur Detection** - Auto-stops if web interface loses focus
4. **Disconnect Handling** - Stops motors when client disconnects
5. **Velocity Limits** - Configurable max linear/angular speeds
6. **Normalization** - Prevents motor saturation

## Development

### Building

```bash
cd ~/ros2_ws
colcon build --packages-select ogre_teleop --symlink-install
bash src/ogre_teleop/create_symlinks.sh  # Required after each build
source install/setup.bash
```

**Tip:** Create alias for convenience:
```bash
alias build_ogre="cd ~/ros2_ws && colcon build --packages-select ogre_teleop --symlink-install && bash src/ogre_teleop/create_symlinks.sh && source install/setup.bash"
```

### Testing

```bash
# Publish test velocity
ros2 topic pub /cmd_vel geometry_msgs/Twist \
  "{linear: {x: 0.5, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}"

# Monitor motor speeds
ros2 topic echo /motor_speeds

# Check camera rate
ros2 topic hz /camera/image_raw/compressed
```

## Troubleshooting

### Camera not showing
- Check if camera_node is running: `ros2 node list`
- Verify camera topic: `ros2 topic hz /camera/image_raw/compressed`
- Stop other camera processes: `pkill -f camera_server.py`

### Motors not responding
- Check I2C: `i2cdetect -y -r 7` (should show 0x40)
- Check motor_control_node logs
- Verify /cmd_vel: `ros2 topic echo /cmd_vel`

### Can't access web interface
- Check Jetson IP: `hostname -I`
- Allow firewall: `sudo ufw allow 8080`
- Verify web_teleop_node is running

### NumPy errors
- Downgrade: `pip3 install 'numpy<2.0'`
- System OpenCV requires NumPy 1.x

## Dependencies

**Python packages:**
- Flask >= 3.0.0
- flask-socketio >= 5.3.0
- adafruit-blinka >= 8.0.0
- adafruit-circuitpython-pca9685 >= 3.4.0
- Jetson.GPIO
- numpy < 2.0

**ROS2 packages:**
- rclpy
- geometry_msgs
- sensor_msgs
- std_msgs
- cv_bridge

**System:**
- OpenCV (from JetPack)
- NVIDIA Argus drivers

## License

MIT License

Copyright (c) 2025 Protomota, LLC

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Project

Part of Project Ogre - Jetson Orin Nano robotics platform.
