#!/usr/bin/env python3
from __future__ import annotations

import math

import cv2
import numpy as np
import rclpy
from cv_bridge import CvBridge
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Image


class CameraNode(Node):
    def __init__(self) -> None:
        super().__init__("camera_node")

        self.declare_parameters(
            namespace="",
            parameters=[
                ("camera_index", 0),
                ("video_source", ""),
                ("fps", 5.0),
                ("frame_width", 640),
                ("frame_height", 480),
                ("use_mock_stream", True),
                ("display_window", False),
                ("debug_mode", False),
            ],
        )

        self.bridge = CvBridge()
        self.capture = None
        self.mock_frame_index = 0
        self.display_window = bool(self.get_parameter("display_window").value)
        self.debug_mode = bool(self.get_parameter("debug_mode").value)
        self.window_name = "Security Camera Feed"

        image_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=5,
            reliability=ReliabilityPolicy.BEST_EFFORT,
        )
        self.publisher_ = self.create_publisher(Image, "/camera_frames", image_qos)

        self._initialize_capture()

        fps = max(1.0, float(self.get_parameter("fps").value))
        self.timer = self.create_timer(1.0 / fps, self.publish_frame)
        self.get_logger().info("Camera node started.")

    def _initialize_capture(self) -> None:
        if bool(self.get_parameter("use_mock_stream").value):
            self.get_logger().info("Using synthetic camera stream.")
            return

        source = str(self.get_parameter("video_source").value).strip()
        camera_index = int(self.get_parameter("camera_index").value)
        width = int(self.get_parameter("frame_width").value)
        height = int(self.get_parameter("frame_height").value)

        capture_source = source if source else camera_index
        self.capture = cv2.VideoCapture(capture_source)

        if not self.capture.isOpened():
            self.get_logger().warning(
                f"Unable to open camera source '{capture_source}'. Falling back to synthetic frames."
            )
            self.capture.release()
            self.capture = None
            return

        self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self.get_logger().info(f"Camera source '{capture_source}' initialized.")

    def _generate_mock_frame(self) -> np.ndarray:
        width = int(self.get_parameter("frame_width").value)
        height = int(self.get_parameter("frame_height").value)
        frame = np.zeros((height, width, 3), dtype=np.uint8)

        gradient = np.linspace(30, 90, width, dtype=np.uint8)
        frame[:, :, 1] = gradient
        frame[:, :, 2] = np.flip(gradient)

        padding = 40
        cv2.rectangle(frame, (padding, padding), (width - padding, height - padding), (60, 60, 60), 2)

        rect_width = 90
        rect_height = 140
        travel = max(1, width - rect_width - (2 * padding))
        x_pos = padding + int((math.sin(self.mock_frame_index / 9.0) + 1.0) * 0.5 * travel)
        y_pos = int(height * 0.32)
        cv2.rectangle(frame, (x_pos, y_pos), (x_pos + rect_width, y_pos + rect_height), (0, 0, 255), -1)
        cv2.circle(frame, (x_pos + rect_width // 2, y_pos - 18), 24, (0, 180, 255), -1)

        cv2.putText(
            frame,
            "SIMULATED SECURITY CAMERA",
            (24, 38),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (255, 255, 255),
            2,
        )
        cv2.putText(
            frame,
            f"frame={self.mock_frame_index:05d}",
            (24, height - 24),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2,
        )

        self.mock_frame_index += 1
        return frame

    def _read_frame(self) -> np.ndarray:
        if self.capture is None:
            return self._generate_mock_frame()

        success, frame = self.capture.read()
        if success and frame is not None:
            return frame

        self.get_logger().warning("Camera read failed. Switching to synthetic stream.")
        self.capture.release()
        self.capture = None
        return self._generate_mock_frame()

    def _render_window(self, frame: np.ndarray) -> None:
        if not self.display_window:
            return
        try:
            cv2.imshow(self.window_name, frame)
            cv2.waitKey(1)
        except cv2.error as exc:
            self.display_window = False
            self.get_logger().warning(f"Display disabled because OpenCV window creation failed: {exc}")

    def publish_frame(self) -> None:
        try:
            frame = self._read_frame()
            msg = self.bridge.cv2_to_imgmsg(frame, encoding="bgr8")
            msg.header.stamp = self.get_clock().now().to_msg()
            msg.header.frame_id = "security_camera"
            self.publisher_.publish(msg)

            if self.debug_mode:
                self.get_logger().debug("Published frame on /camera_frames")

            self._render_window(frame)
        except Exception as exc:  # pylint: disable=broad-except
            self.get_logger().error(f"Camera publish cycle failed: {exc}")

    def destroy_node(self) -> bool:
        if self.capture is not None:
            self.capture.release()
        if self.display_window:
            cv2.destroyAllWindows()
        return super().destroy_node()


def main(args=None) -> None:
    rclpy.init(args=args)
    node = CameraNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.get_logger().info("Camera node interrupted.")
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
