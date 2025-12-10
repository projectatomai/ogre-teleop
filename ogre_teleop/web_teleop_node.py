#!/usr/bin/env python3
"""
Web Teleoperation Node

Flask server with WebSocket support for keyboard-based robot control.
Streams camera feed and publishes velocity commands to /cmd_vel.
"""

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from sensor_msgs.msg import CompressedImage
from flask import Flask, render_template, Response
from flask_socketio import SocketIO, emit
import threading
import os
from ament_index_python.packages import get_package_share_directory


class WebTeleopNode(Node):
    """ROS2 node for web-based teleoperation."""

    def __init__(self):
        super().__init__('web_teleop_node')

        # Declare parameters
        self.declare_parameter('host', '0.0.0.0')
        self.declare_parameter('port', 8080)
        self.declare_parameter('base_speed', 0.5)
        self.declare_parameter('max_linear_speed', 1.0)
        self.declare_parameter('max_angular_speed', 1.0)

        # Get parameters
        self.host = self.get_parameter('host').value
        self.port = self.get_parameter('port').value
        self.base_speed = self.get_parameter('base_speed').value
        self.max_linear_speed = self.get_parameter('max_linear_speed').value
        self.max_angular_speed = self.get_parameter('max_angular_speed').value

        self.get_logger().info('Web Teleop Node starting...')
        self.get_logger().info(f'Server: http://{self.host}:{self.port}')
        self.get_logger().info(f'Base speed: {self.base_speed * 100}%')

        # Publisher for velocity commands
        self.cmd_vel_pub = self.create_publisher(Twist, '/cmd_vel', 10)

        # Subscriber for camera images
        self.latest_image = None
        self.image_lock = threading.Lock()
        self.image_sub = self.create_subscription(
            CompressedImage,
            '/camera/image_raw/compressed',
            self.image_callback,
            10
        )

        # Current velocity state
        self.current_vx = 0.0
        self.current_vy = 0.0
        self.current_vtheta = 0.0
        self.current_speed_multiplier = 0.5  # Default 50%

        # Active keys set (for simultaneous key presses)
        self.active_keys = set()
        self.keys_lock = threading.Lock()

        self.get_logger().info('Web Teleop Node initialized')

    def image_callback(self, msg: CompressedImage):
        """Store latest compressed image for MJPEG streaming."""
        with self.image_lock:
            self.latest_image = msg.data

    def get_latest_image(self):
        """Get latest camera image (thread-safe)."""
        with self.image_lock:
            return self.latest_image

    def update_velocity_from_keys(self, active_keys: set, speed_multiplier: float):
        """
        Calculate velocity from active keys and publish.

        Args:
            active_keys: Set of currently pressed key names
            speed_multiplier: Speed multiplier 0.0-1.0
        """
        vx = 0.0
        vy = 0.0
        vtheta = 0.0

        # Forward/backward (W/S or ArrowUp/ArrowDown)
        if 'w' in active_keys or 'ArrowUp' in active_keys:
            vx += 1.0
        if 's' in active_keys or 'ArrowDown' in active_keys:
            vx -= 1.0

        # Strafe left/right (Q/E)
        if 'q' in active_keys:
            vy += 1.0  # Strafe left
        if 'e' in active_keys:
            vy -= 1.0  # Strafe right

        # Rotate left/right (A/D or ArrowLeft/ArrowRight)
        if 'a' in active_keys or 'ArrowLeft' in active_keys:
            vtheta += 1.0  # Rotate CCW
        if 'd' in active_keys or 'ArrowRight' in active_keys:
            vtheta -= 1.0  # Rotate CW

        # Apply speed multiplier
        vx *= speed_multiplier
        vy *= speed_multiplier
        vtheta *= speed_multiplier

        # Scale by max speeds
        vx *= self.max_linear_speed
        vy *= self.max_linear_speed
        vtheta *= self.max_angular_speed

        # Store current velocity
        self.current_vx = vx
        self.current_vy = vy
        self.current_vtheta = vtheta

        # Publish Twist message
        msg = Twist()
        msg.linear.x = vx
        msg.linear.y = vy
        msg.angular.z = vtheta
        self.cmd_vel_pub.publish(msg)

        # Log significant velocity changes
        if abs(vx) > 0.01 or abs(vy) > 0.01 or abs(vtheta) > 0.01:
            self.get_logger().debug(
                f'Published velocity: vx={vx:.2f}, vy={vy:.2f}, vθ={vtheta:.2f}'
            )

    def stop_robot(self):
        """Publish zero velocity to stop robot."""
        msg = Twist()
        msg.linear.x = 0.0
        msg.linear.y = 0.0
        msg.angular.z = 0.0
        self.cmd_vel_pub.publish(msg)
        self.current_vx = 0.0
        self.current_vy = 0.0
        self.current_vtheta = 0.0
        self.get_logger().info('Robot stopped')


# Global ROS2 node instance (accessed by Flask routes)
ros_node = None

# Flask application (will be initialized in create_app())
app = None
socketio = None


def create_app(package_share_dir):
    """Create and configure Flask app with proper paths."""
    global app, socketio

    template_folder = os.path.join(package_share_dir, 'web_interface', 'templates')
    static_folder = os.path.join(package_share_dir, 'web_interface', 'static')

    app = Flask(__name__,
                template_folder=template_folder,
                static_folder=static_folder)
    app.config['SECRET_KEY'] = 'ogre-teleop-secret'
    socketio = SocketIO(app, cors_allowed_origins='*')

    # Register routes
    register_routes(app, socketio)

    return app, socketio


def register_routes(app, socketio):
    """Register Flask routes and SocketIO handlers."""

    @app.route('/')
    def index():
        """Serve main control interface."""
        return render_template('index.html')

    @app.route('/video_feed')
    def video_feed():
        """MJPEG video stream from ROS2 camera topic."""
        def generate():
            while True:
                if ros_node is None:
                    continue

                image_data = ros_node.get_latest_image()
                if image_data is None:
                    continue

                # Yield JPEG frame in multipart format
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + image_data + b'\r\n')

        return Response(generate(),
                        mimetype='multipart/x-mixed-replace; boundary=frame')

    @socketio.on('connect')
    def handle_connect():
        """Handle client connection."""
        if ros_node:
            ros_node.get_logger().info('Web client connected')
        emit('connection_status', {'status': 'connected'})

    @socketio.on('disconnect')
    def handle_disconnect():
        """Handle client disconnection - stop robot for safety."""
        if ros_node:
            ros_node.get_logger().info('Web client disconnected')
            ros_node.stop_robot()

    @socketio.on('keydown')
    def handle_keydown(data):
        """Handle key press event."""
        if ros_node is None:
            return

        key = data.get('key', '').lower()

        with ros_node.keys_lock:
            ros_node.active_keys.add(key)
            speed_multiplier = data.get('speed', 0.5)
            ros_node.current_speed_multiplier = speed_multiplier
            ros_node.update_velocity_from_keys(ros_node.active_keys, speed_multiplier)

    @socketio.on('keyup')
    def handle_keyup(data):
        """Handle key release event."""
        if ros_node is None:
            return

        key = data.get('key', '').lower()

        with ros_node.keys_lock:
            ros_node.active_keys.discard(key)
            ros_node.update_velocity_from_keys(
                ros_node.active_keys,
                ros_node.current_speed_multiplier
            )

    @socketio.on('emergency_stop')
    def handle_emergency_stop():
        """Handle emergency stop button."""
        if ros_node:
            ros_node.get_logger().warn('Emergency stop triggered!')
            with ros_node.keys_lock:
                ros_node.active_keys.clear()
            ros_node.stop_robot()


def spin_ros_node():
    """Run ROS2 spin in background thread."""
    global ros_node
    rclpy.spin(ros_node)


def main(args=None):
    """Main entry point."""
    global ros_node, app, socketio

    # Initialize ROS2
    rclpy.init(args=args)

    try:
        # Create ROS2 node
        ros_node = WebTeleopNode()

        # Create Flask app with proper paths
        package_share = get_package_share_directory('ogre_teleop')
        app, socketio = create_app(package_share)

        ros_node.get_logger().info(f'Template folder: {app.template_folder}')
        ros_node.get_logger().info(f'Static folder: {app.static_folder}')

        # Start ROS2 spin in background thread
        ros_thread = threading.Thread(target=spin_ros_node, daemon=True)
        ros_thread.start()

        ros_node.get_logger().info('ROS2 node spinning in background thread')
        ros_node.get_logger().info(f'Starting Flask server on http://{ros_node.host}:{ros_node.port}')
        ros_node.get_logger().info('Control interface ready!')

        # Run Flask server (blocking)
        # Note: allow_unsafe_werkzeug=True is required for Flask-SocketIO 5.x
        socketio.run(app, host=ros_node.host, port=ros_node.port,
                    debug=False, allow_unsafe_werkzeug=True)

    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f'Error in web teleop node: {e}')
        import traceback
        traceback.print_exc()
    finally:
        if ros_node:
            ros_node.stop_robot()
            ros_node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
