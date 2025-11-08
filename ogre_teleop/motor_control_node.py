#!/usr/bin/env python3
"""
Motor Control Node for Mecanum Drive

Subscribes to /cmd_vel and controls motors via MotorController.
Includes safety watchdog to stop motors if no commands received.
"""

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from std_msgs.msg import Float32MultiArray
from .motor_controller import MotorController
import time


class MotorControlNode(Node):
    """ROS2 node for motor control with mecanum drive kinematics."""

    def __init__(self):
        super().__init__('motor_control_node')

        # Declare parameters
        self.declare_parameter('i2c_address', 0x40)
        self.declare_parameter('pwm_frequency', 1000)
        self.declare_parameter('max_linear_speed', 1.0)
        self.declare_parameter('max_angular_speed', 1.0)
        self.declare_parameter('watchdog_timeout', 1.0)  # seconds

        # Get parameters
        i2c_address = self.get_parameter('i2c_address').value
        pwm_frequency = self.get_parameter('pwm_frequency').value
        self.max_linear_speed = self.get_parameter('max_linear_speed').value
        self.max_angular_speed = self.get_parameter('max_angular_speed').value
        self.watchdog_timeout = self.get_parameter('watchdog_timeout').value

        self.get_logger().info('Motor Control Node starting...')
        self.get_logger().info(f'I2C: 0x{i2c_address:02X}, PWM: {pwm_frequency} Hz')
        self.get_logger().info(f'Max speeds - Linear: {self.max_linear_speed}, Angular: {self.max_angular_speed}')

        # Initialize motor controller
        try:
            self.motor_controller = MotorController(
                i2c_address=i2c_address,
                pwm_frequency=pwm_frequency,
                max_speed=1.0  # We'll scale velocity inputs ourselves
            )
            self.get_logger().info('Motor controller initialized')
        except Exception as e:
            self.get_logger().error(f'Failed to initialize motor controller: {e}')
            raise

        # Subscribe to cmd_vel
        self.cmd_vel_sub = self.create_subscription(
            Twist,
            '/cmd_vel',
            self.cmd_vel_callback,
            10
        )

        # Publisher for motor speeds (debugging)
        self.motor_speeds_pub = self.create_publisher(
            Float32MultiArray,
            '/motor_speeds',
            10
        )

        # Watchdog timer
        self.last_cmd_time = time.time()
        self.watchdog_timer = self.create_timer(0.1, self.watchdog_callback)

        # Current velocity (for debugging)
        self.current_vx = 0.0
        self.current_vy = 0.0
        self.current_vtheta = 0.0

        self.get_logger().info('Motor Control Node ready!')
        self.get_logger().info(f'Subscribed to: /cmd_vel')
        self.get_logger().info(f'Publishing to: /motor_speeds')
        self.get_logger().info(f'Watchdog timeout: {self.watchdog_timeout}s')

    def cmd_vel_callback(self, msg: Twist):
        """
        Handle incoming velocity commands.

        Args:
            msg: Twist message with linear.x, linear.y, angular.z
        """
        # Extract velocities
        vx = msg.linear.x   # Forward/backward
        vy = msg.linear.y   # Strafe left/right
        vtheta = msg.angular.z  # Rotation

        # Scale by max speeds
        vx = max(-1.0, min(1.0, vx / self.max_linear_speed))
        vy = max(-1.0, min(1.0, vy / self.max_linear_speed))
        vtheta = max(-1.0, min(1.0, vtheta / self.max_angular_speed))

        # Update last command time
        self.last_cmd_time = time.time()

        # Store current velocity
        self.current_vx = vx
        self.current_vy = vy
        self.current_vtheta = vtheta

        # Send to motor controller
        try:
            self.motor_controller.set_velocity(vx, vy, vtheta)
        except Exception as e:
            self.get_logger().error(f'Failed to set motor velocity: {e}')
            return

        # Publish motor speeds for debugging
        self._publish_motor_speeds(vx, vy, vtheta)

        # Log velocity changes (only when non-zero or stopping)
        if abs(vx) > 0.01 or abs(vy) > 0.01 or abs(vtheta) > 0.01:
            self.get_logger().debug(
                f'Velocity: vx={vx:.2f}, vy={vy:.2f}, vθ={vtheta:.2f}'
            )

    def _publish_motor_speeds(self, vx: float, vy: float, vtheta: float):
        """
        Publish individual motor speeds for debugging.

        Args:
            vx: Forward/backward velocity
            vy: Strafe velocity
            vtheta: Rotational velocity
        """
        # Calculate individual motor speeds (same as in MotorController)
        fl_speed = vx + vy + vtheta  # M4
        fr_speed = vx - vy - vtheta  # M1
        rl_speed = vx - vy + vtheta  # M3
        rr_speed = vx + vy - vtheta  # M2

        # Normalize
        speeds = [fl_speed, fr_speed, rl_speed, rr_speed]
        max_magnitude = max(abs(s) for s in speeds)
        if max_magnitude > 1.0:
            scale = 1.0 / max_magnitude
            fl_speed *= scale
            fr_speed *= scale
            rl_speed *= scale
            rr_speed *= scale

        # Publish as [M1, M2, M3, M4] (FR, RR, RL, FL)
        msg = Float32MultiArray()
        msg.data = [fr_speed, rr_speed, rl_speed, fl_speed]
        self.motor_speeds_pub.publish(msg)

    def watchdog_callback(self):
        """
        Safety watchdog: stop motors if no command received within timeout.
        """
        time_since_last_cmd = time.time() - self.last_cmd_time

        if time_since_last_cmd > self.watchdog_timeout:
            # Only stop if motors are currently moving
            if (abs(self.current_vx) > 0.01 or
                abs(self.current_vy) > 0.01 or
                abs(self.current_vtheta) > 0.01):

                self.get_logger().warn(
                    f'Watchdog timeout ({self.watchdog_timeout}s) - stopping motors'
                )
                self.motor_controller.stop()

                # Reset current velocity
                self.current_vx = 0.0
                self.current_vy = 0.0
                self.current_vtheta = 0.0

                # Publish zero speeds
                self._publish_motor_speeds(0.0, 0.0, 0.0)

    def destroy_node(self):
        """Clean up on node shutdown."""
        self.get_logger().info('Shutting down motor control node...')
        self.motor_controller.stop()
        self.motor_controller.cleanup()
        super().destroy_node()


def main(args=None):
    """Main entry point for motor control node."""
    rclpy.init(args=args)

    try:
        node = MotorControlNode()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f'Error in motor control node: {e}')
        import traceback
        traceback.print_exc()
    finally:
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
