#!/usr/bin/env python3
from __future__ import annotations

import cv2
import numpy as np
import rclpy
from cv_bridge import CvBridge
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Image

from intelligent_security_system.msg import Detection
from intelligent_security_system.utils.event_utils import clamp


class VisionNode(Node):
    def __init__(self) -> None:
        super().__init__("vision_node")

        self.declare_parameters(
            namespace="",
            parameters=[
                ("motion_threshold", 210),
                ("min_area", 1500),
                ("confidence_floor", 0.35),
                ("display_window", False),
                ("debug_mode", False),
                ("history", 200),
                ("dilation_iterations", 2),
            ],
        )

        self.bridge = CvBridge()
        self.display_window = bool(self.get_parameter("display_window").value)
        self.debug_mode = bool(self.get_parameter("debug_mode").value)
        self.window_name = "Vision Detections"

        image_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=5,
            reliability=ReliabilityPolicy.BEST_EFFORT,
        )
        event_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=20,
            reliability=ReliabilityPolicy.RELIABLE,
        )

        self.subscription = self.create_subscription(Image, "/camera_frames", self.image_callback, image_qos)
        self.publisher_ = self.create_publisher(Detection, "/detections", event_qos)
        self.background_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=int(self.get_parameter("history").value),
            varThreshold=32,
            detectShadows=True,
        )

        self.kernel = np.ones((5, 5), dtype=np.uint8)
        self.get_logger().info("Vision node started with OpenCV motion detection.")

    def _render_window(self, frame: np.ndarray) -> None:
        if not self.display_window:
            return
        try:
            cv2.imshow(self.window_name, frame)
            cv2.waitKey(1)
        except cv2.error as exc:
            self.display_window = False
            self.get_logger().warning(f"Vision display disabled: {exc}")

    def image_callback(self, msg: Image) -> None:
        try:
            frame = self.bridge.imgmsg_to_cv2(msg, desired_encoding="bgr8")
            mask = self.background_subtractor.apply(frame)
            _, mask = cv2.threshold(mask, int(self.get_parameter("motion_threshold").value), 255, cv2.THRESH_BINARY)
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, self.kernel)
            mask = cv2.dilate(mask, self.kernel, iterations=int(self.get_parameter("dilation_iterations").value))

            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            min_area = float(self.get_parameter("min_area").value)
            confidence_floor = float(self.get_parameter("confidence_floor").value)
            frame_area = float(frame.shape[0] * frame.shape[1])
            published = 0
            annotated = frame.copy()

            for index, contour in enumerate(contours):
                area = cv2.contourArea(contour)
                if area < min_area:
                    continue

                x_pos, y_pos, width, height = cv2.boundingRect(contour)
                roi = mask[y_pos : y_pos + height, x_pos : x_pos + width]
                mean_activation = float(np.mean(roi) / 255.0) if roi.size else 0.0
                motion_score = clamp((area / frame_area) * 8.0)
                confidence = clamp(0.25 + (0.45 * motion_score) + (0.30 * mean_activation))

                if confidence < confidence_floor:
                    continue

                detection = Detection()
                detection.header = msg.header
                detection.detection_id = f"{msg.header.stamp.sec}_{msg.header.stamp.nanosec}_{index}"
                detection.label = "motion"
                detection.confidence = float(confidence)
                detection.motion_score = float(motion_score)
                detection.bbox_x = int(x_pos)
                detection.bbox_y = int(y_pos)
                detection.bbox_width = int(width)
                detection.bbox_height = int(height)
                detection.is_motion = True
                detection.source = "opencv_mog2"
                detection.image_uri = ""
                self.publisher_.publish(detection)
                published += 1

                cv2.rectangle(annotated, (x_pos, y_pos), (x_pos + width, y_pos + height), (0, 255, 0), 2)
                cv2.putText(
                    annotated,
                    f"motion {confidence:.2f}",
                    (x_pos, max(24, y_pos - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 0),
                    2,
                )

            if published == 0 and self.debug_mode:
                self.get_logger().debug("No detections extracted from current frame.")
            elif published > 0 and self.debug_mode:
                self.get_logger().debug(f"Published {published} detection(s) on /detections")

            self._render_window(annotated)
        except Exception as exc:  # pylint: disable=broad-except
            self.get_logger().error(f"Vision processing failed: {exc}")

    def destroy_node(self) -> bool:
        if self.display_window:
            cv2.destroyAllWindows()
        return super().destroy_node()


def main(args=None) -> None:
    rclpy.init(args=args)
    node = VisionNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.get_logger().info("Vision node interrupted.")
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
