#!/usr/bin/env python3
"""
Camera Node for IMX477 Camera

Captures frames from IMX477 camera using GStreamer and publishes
compressed images to ROS2 topic for web streaming.
"""

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import CompressedImage
import cv2
import threading
import numpy as np


class CameraNode(Node):
    """ROS2 node for camera capture and publishing."""

    def __init__(self):
        super().__init__('camera_node')

        # Declare parameters
        self.declare_parameter('width', 1920)
        self.declare_parameter('height', 1080)
        self.declare_parameter('framerate', 30)
        self.declare_parameter('sensor_id', 0)
        self.declare_parameter('jpeg_quality', 80)
        self.declare_parameter('publish_rate', 30.0)  # Hz

        # Get parameters
        width = self.get_parameter('width').value
        height = self.get_parameter('height').value
        framerate = self.get_parameter('framerate').value
        sensor_id = self.get_parameter('sensor_id').value
        self.jpeg_quality = self.get_parameter('jpeg_quality').value
        publish_rate = self.get_parameter('publish_rate').value

        self.get_logger().info('Camera Node starting...')
        self.get_logger().info(f'Resolution: {width}x{height} @ {framerate} FPS')
        self.get_logger().info(f'JPEG quality: {self.jpeg_quality}%')

        # Build GStreamer pipeline
        self.gstreamer_pipeline = (
            f"nvarguscamerasrc sensor-id={sensor_id} ! "
            f"video/x-raw(memory:NVMM),width={width},height={height},framerate={framerate}/1 ! "
            "nvvidconv ! "
            "video/x-raw,format=BGRx ! "
            "videoconvert ! "
            "video/x-raw,format=BGR ! "
            "appsink"
        )

        # Camera capture variables
        self.cap = None
        self.lock = threading.Lock()
        self.current_frame = None
        self.running = False

        # Publisher for compressed images
        self.image_pub = self.create_publisher(
            CompressedImage,
            '/camera/image_raw/compressed',
            10
        )

        # Start camera capture
        try:
            self._start_camera()
            self.get_logger().info('Camera opened successfully')
        except Exception as e:
            self.get_logger().error(f'Failed to start camera: {e}')
            raise

        # Timer for publishing frames
        publish_period = 1.0 / publish_rate
        self.publish_timer = self.create_timer(publish_period, self.publish_frame)

        self.frame_count = 0
        self.get_logger().info('Camera Node ready!')
        self.get_logger().info(f'Publishing to: /camera/image_raw/compressed')

    def _start_camera(self):
        """Initialize and start camera capture in background thread."""
        self.get_logger().info('Opening camera with GStreamer...')
        self.cap = cv2.VideoCapture(self.gstreamer_pipeline, cv2.CAP_GSTREAMER)

        if not self.cap.isOpened():
            raise RuntimeError("Failed to open camera with GStreamer pipeline")

        # Start background thread for frame capture
        self.running = True
        self.capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
        self.capture_thread.start()

    def _capture_loop(self):
        """Background thread to continuously read frames from camera."""
        while self.running:
            ret, frame = self.cap.read()
            if ret:
                with self.lock:
                    self.current_frame = frame
            else:
                self.get_logger().warn('Failed to read frame from camera')

    def _get_frame(self):
        """Get the latest frame (thread-safe)."""
        with self.lock:
            if self.current_frame is None:
                return None
            return self.current_frame.copy()

    def publish_frame(self):
        """Publish current frame as compressed image."""
        frame = self._get_frame()

        if frame is None:
            return

        # Encode frame as JPEG
        encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), self.jpeg_quality]
        ret, buffer = cv2.imencode('.jpg', frame, encode_param)

        if not ret:
            self.get_logger().warn('Failed to encode frame as JPEG')
            return

        # Create CompressedImage message
        msg = CompressedImage()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'camera'
        msg.format = 'jpeg'
        msg.data = buffer.tobytes()

        # Publish
        self.image_pub.publish(msg)

        self.frame_count += 1
        if self.frame_count % 300 == 0:  # Log every 10 seconds at 30 FPS
            self.get_logger().info(f'Published {self.frame_count} frames')

    def destroy_node(self):
        """Clean up camera resources on shutdown."""
        self.get_logger().info('Shutting down camera node...')
        self.running = False

        # Wait for capture thread to finish
        if hasattr(self, 'capture_thread') and self.capture_thread.is_alive():
            self.capture_thread.join(timeout=1.0)

        # Release camera
        if self.cap is not None:
            self.cap.release()
            self.get_logger().info('Camera released')

        super().destroy_node()


def main(args=None):
    """Main entry point for camera node."""
    rclpy.init(args=args)

    try:
        node = CameraNode()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f'Error in camera node: {e}')
        import traceback
        traceback.print_exc()
    finally:
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
