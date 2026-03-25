#!/usr/bin/env python3
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Deque, List

import rclpy
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy

from intelligent_security_system.msg import Detection, SecurityEvent
from intelligent_security_system.utils.event_utils import clamp, safe_json_dumps, severity_from_score


@dataclass
class BufferedDetection:
    detection: Detection
    received_at: float


class ProcessingNode(Node):
    def __init__(self) -> None:
        super().__init__("processing_node")

        self.declare_parameters(
            namespace="",
            parameters=[
                ("aggregation_window_sec", 2.0),
                ("publish_period_sec", 2.0),
                ("min_confidence", 0.35),
                ("min_motion_score", 0.05),
                ("noise_bbox_area_min", 1200),
                ("max_detections_in_window", 100),
                ("suspicious_threshold", 0.55),
                ("emit_normal_events", True),
                ("debug_mode", False),
            ],
        )

        event_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=20,
            reliability=ReliabilityPolicy.RELIABLE,
        )

        self.subscription = self.create_subscription(Detection, "/detections", self.detection_callback, event_qos)
        self.publisher_ = self.create_publisher(SecurityEvent, "/processed_events", event_qos)
        self.buffer: Deque[BufferedDetection] = deque()
        self.event_index = 0
        self.debug_mode = bool(self.get_parameter("debug_mode").value)

        publish_period = max(0.5, float(self.get_parameter("publish_period_sec").value))
        self.timer = self.create_timer(publish_period, self.publish_event_window)
        self.get_logger().info("Processing node started.")

    def _prune_buffer(self) -> None:
        cutoff = self.get_clock().now().nanoseconds / 1e9 - float(self.get_parameter("aggregation_window_sec").value)
        while self.buffer and self.buffer[0].received_at < cutoff:
            self.buffer.popleft()

    def detection_callback(self, msg: Detection) -> None:
        try:
            bbox_area = msg.bbox_width * msg.bbox_height
            if msg.confidence < float(self.get_parameter("min_confidence").value):
                if self.debug_mode:
                    self.get_logger().debug(f"Filtered low-confidence detection {msg.detection_id}")
                return
            if msg.motion_score < float(self.get_parameter("min_motion_score").value):
                if self.debug_mode:
                    self.get_logger().debug(f"Filtered low-motion detection {msg.detection_id}")
                return
            if bbox_area < int(self.get_parameter("noise_bbox_area_min").value):
                if self.debug_mode:
                    self.get_logger().debug(f"Filtered small detection {msg.detection_id}")
                return

            now_sec = self.get_clock().now().nanoseconds / 1e9
            self.buffer.append(BufferedDetection(detection=msg, received_at=now_sec))
            max_items = int(self.get_parameter("max_detections_in_window").value)
            while len(self.buffer) > max_items:
                self.buffer.popleft()

            if self.debug_mode:
                self.get_logger().debug(f"Accepted detection {msg.detection_id}; buffered={len(self.buffer)}")
        except Exception as exc:  # pylint: disable=broad-except
            self.get_logger().error(f"Detection buffering failed: {exc}")

    def _build_context(self, detections: List[Detection], threat_score: float) -> str:
        payload = {
            "window_seconds": float(self.get_parameter("aggregation_window_sec").value),
            "threat_score": round(float(threat_score), 4),
            "detections": [
                {
                    "detection_id": det.detection_id,
                    "label": det.label,
                    "confidence": round(float(det.confidence), 4),
                    "motion_score": round(float(det.motion_score), 4),
                    "bbox": {
                        "x": int(det.bbox_x),
                        "y": int(det.bbox_y),
                        "width": int(det.bbox_width),
                        "height": int(det.bbox_height),
                    },
                    "source": det.source,
                }
                for det in detections[:10]
            ],
        }
        return safe_json_dumps(payload)

    def publish_event_window(self) -> None:
        try:
            self._prune_buffer()
            detections = [buffered.detection for buffered in self.buffer]

            event = SecurityEvent()
            event.header.stamp = self.get_clock().now().to_msg()
            event.header.frame_id = "security_pipeline"
            event.event_id = f"event-{event.header.stamp.sec}-{self.event_index:05d}"
            self.event_index += 1

            if detections:
                detection_count = len(detections)
                average_confidence = sum(det.confidence for det in detections) / detection_count
                average_motion = sum(det.motion_score for det in detections) / detection_count
                density_bonus = clamp(detection_count / 5.0) * 0.2
                threat_score = clamp((0.5 * average_confidence) + (0.3 * average_motion) + density_bonus)
                provisional_suspicious = threat_score >= float(self.get_parameter("suspicious_threshold").value)
                severity = severity_from_score(threat_score)
                top_detection = max(detections, key=lambda det: det.confidence)
                summary = (
                    f"{detection_count} detections aggregated; top={top_detection.label} "
                    f"confidence={top_detection.confidence:.2f}; threat={threat_score:.2f}"
                )

                event.detection_count = detection_count
                event.average_confidence = float(average_confidence)
                event.average_motion = float(average_motion)
                event.threat_score = float(threat_score)
                event.suspicious = bool(provisional_suspicious)
                event.severity = severity
                event.summary = summary
                event.serialized_context = self._build_context(detections, threat_score)
                self.buffer.clear()
            else:
                if not bool(self.get_parameter("emit_normal_events").value):
                    return

                event.detection_count = 0
                event.average_confidence = 0.0
                event.average_motion = 0.0
                event.threat_score = 0.0
                event.suspicious = False
                event.severity = "normal"
                event.summary = "No detections in current aggregation window."
                event.serialized_context = self._build_context([], 0.0)

            self.publisher_.publish(event)
            self.get_logger().info(
                f"Published processed event {event.event_id} "
                f"(count={event.detection_count}, threat={event.threat_score:.2f}, suspicious={event.suspicious})"
            )
        except Exception as exc:  # pylint: disable=broad-except
            self.get_logger().error(f"Event aggregation failed: {exc}")


def main(args=None) -> None:
    rclpy.init(args=args)
    node = ProcessingNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.get_logger().info("Processing node interrupted.")
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
