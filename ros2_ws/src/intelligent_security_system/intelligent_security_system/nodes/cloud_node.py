#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Optional, Tuple

import cv2
import rclpy
from cv_bridge import CvBridge
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from rclpy.task import Future
from sensor_msgs.msg import Image

from intelligent_security_system.msg import SecurityEvent
from intelligent_security_system.srv import SecurityDecision
from intelligent_security_system.utils.event_utils import safe_json_loads, sanitize_token, utc_timestamp

try:
    import boto3
except ImportError:  # pragma: no cover - environment specific
    boto3 = None


class CloudNode(Node):
    def __init__(self) -> None:
        super().__init__("cloud_node")

        self.declare_parameters(
            namespace="",
            parameters=[
                ("aws_region", "us-east-1"),
                ("s3_bucket", "intelligent-security-events"),
                ("kinesis_stream", "security-events-stream"),
                ("mock_mode", True),
                ("local_spool_dir", "cloud_spool"),
                ("store_only_suspicious_images", True),
                ("service_wait_sec", 2.0),
                ("debug_mode", False),
            ],
        )

        self.bridge = CvBridge()
        self.latest_frame = None
        self.latest_frame_stamp = ""
        self.debug_mode = bool(self.get_parameter("debug_mode").value)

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

        self.frame_subscription = self.create_subscription(Image, "/camera_frames", self.camera_callback, image_qos)
        self.event_subscription = self.create_subscription(SecurityEvent, "/processed_events", self.event_callback, event_qos)
        self.client = self.create_client(SecurityDecision, "/security_decision")
        self.pending: Dict[Future, SecurityEvent] = {}

        spool_dir = Path(str(self.get_parameter("local_spool_dir").value))
        self.spool_dir = spool_dir if spool_dir.is_absolute() else Path.cwd() / spool_dir
        (self.spool_dir / "events").mkdir(parents=True, exist_ok=True)
        (self.spool_dir / "images").mkdir(parents=True, exist_ok=True)

        self.mock_mode = bool(self.get_parameter("mock_mode").value)
        self.s3_client = None
        self.kinesis_client = None
        self._initialize_aws_clients()
        self.get_logger().info("Cloud node started.")

    def _initialize_aws_clients(self) -> None:
        if self.mock_mode:
            self.get_logger().info("Cloud node running in mock mode; data will be written locally.")
            return
        if boto3 is None:
            self.get_logger().warning("boto3 is not installed. Falling back to mock cloud persistence.")
            self.mock_mode = True
            return

        try:
            session = boto3.session.Session(region_name=str(self.get_parameter("aws_region").value))
            self.s3_client = session.client("s3")
            self.kinesis_client = session.client("kinesis")
            self.get_logger().info("AWS clients initialized.")
        except Exception as exc:  # pylint: disable=broad-except
            self.get_logger().warning(f"AWS initialization failed. Falling back to mock mode: {exc}")
            self.mock_mode = True
            self.s3_client = None
            self.kinesis_client = None

    def camera_callback(self, msg: Image) -> None:
        try:
            self.latest_frame = self.bridge.imgmsg_to_cv2(msg, desired_encoding="bgr8")
            self.latest_frame_stamp = f"{msg.header.stamp.sec}_{msg.header.stamp.nanosec}"
        except Exception as exc:  # pylint: disable=broad-except
            self.get_logger().error(f"Cloud image buffering failed: {exc}")

    def event_callback(self, msg: SecurityEvent) -> None:
        try:
            wait_sec = float(self.get_parameter("service_wait_sec").value)
            if not self.client.wait_for_service(timeout_sec=wait_sec):
                self.get_logger().warning("Decision service unavailable for cloud enrichment; storing processed event only.")
                self.persist_event(msg, None)
                return

            request = SecurityDecision.Request()
            request.event_id = msg.event_id
            request.detection_count = msg.detection_count
            request.average_confidence = msg.average_confidence
            request.average_motion = msg.average_motion
            request.threat_score = msg.threat_score
            request.provisional_suspicious = msg.suspicious
            request.severity = msg.severity
            request.summary = msg.summary
            request.serialized_context = msg.serialized_context

            future = self.client.call_async(request)
            self.pending[future] = msg
            future.add_done_callback(self.handle_decision_response)
        except Exception as exc:  # pylint: disable=broad-except
            self.get_logger().error(f"Cloud decision request failed: {exc}")

    def handle_decision_response(self, future: Future) -> None:
        event = self.pending.pop(future, None)
        if event is None:
            return
        try:
            response = future.result()
            self.persist_event(event, response)
        except Exception as exc:  # pylint: disable=broad-except
            self.get_logger().error(f"Cloud decision response failed for {event.event_id}: {exc}")
            self.persist_event(event, None)

    def _encode_latest_frame(self) -> Optional[bytes]:
        if self.latest_frame is None:
            return None
        success, encoded = cv2.imencode(".jpg", self.latest_frame)
        if not success:
            return None
        return encoded.tobytes()

    def _build_payload(
        self, event: SecurityEvent, decision: Optional[SecurityDecision.Response]
    ) -> Dict[str, object]:
        return {
            "event_id": event.event_id,
            "ingested_at": utc_timestamp(),
            "source": {
                "ros_topic": "/processed_events",
                "frame_topic": "/camera_frames",
                "frame_stamp": self.latest_frame_stamp,
            },
            "pipeline_metrics": {
                "detection_count": int(event.detection_count),
                "average_confidence": round(float(event.average_confidence), 4),
                "average_motion": round(float(event.average_motion), 4),
                "threat_score": round(float(event.threat_score), 4),
                "provisional_suspicious": bool(event.suspicious),
                "severity": event.severity,
                "summary": event.summary,
            },
            "decision": {
                "available": decision is not None,
                "suspicious": bool(decision.suspicious) if decision is not None else bool(event.suspicious),
                "final_score": round(float(decision.final_score), 4) if decision is not None else None,
                "severity": decision.severity if decision is not None else event.severity,
                "rationale": decision.rationale if decision is not None else "decision_service_unavailable",
            },
            "context": safe_json_loads(event.serialized_context),
        }

    def _write_local_mock(self, payload: Dict[str, object], image_bytes: Optional[bytes]) -> Tuple[Path, Optional[Path]]:
        event_id = sanitize_token(str(payload["event_id"]))
        event_path = self.spool_dir / "events" / f"{event_id}.json"
        image_path = self.spool_dir / "images" / f"{event_id}.jpg" if image_bytes else None

        event_path.write_text(json.dumps(payload, indent=2, ensure_ascii=True), encoding="utf-8")
        if image_path is not None:
            image_path.write_bytes(image_bytes)
        return event_path, image_path

    def _upload_to_aws(self, payload: Dict[str, object], image_bytes: Optional[bytes]) -> None:
        if self.s3_client is None or self.kinesis_client is None:
            raise RuntimeError("AWS clients are not initialized")

        event_key = f"events/{sanitize_token(str(payload['event_id']))}.json"
        self.s3_client.put_object(
            Bucket=str(self.get_parameter("s3_bucket").value),
            Key=event_key,
            Body=json.dumps(payload, ensure_ascii=True).encode("utf-8"),
            ContentType="application/json",
        )

        if image_bytes:
            image_key = f"images/{sanitize_token(str(payload['event_id']))}.jpg"
            self.s3_client.put_object(
                Bucket=str(self.get_parameter("s3_bucket").value),
                Key=image_key,
                Body=image_bytes,
                ContentType="image/jpeg",
            )

        self.kinesis_client.put_record(
            StreamName=str(self.get_parameter("kinesis_stream").value),
            Data=json.dumps(payload, ensure_ascii=True).encode("utf-8"),
            PartitionKey=sanitize_token(str(payload["event_id"])),
        )

    def persist_event(self, event: SecurityEvent, decision: Optional[SecurityDecision.Response]) -> None:
        payload = self._build_payload(event, decision)
        store_image = True
        if bool(self.get_parameter("store_only_suspicious_images").value):
            store_image = bool(payload["decision"]["suspicious"])
        image_bytes = self._encode_latest_frame() if store_image else None

        if self.mock_mode:
            event_path, image_path = self._write_local_mock(payload, image_bytes)
            image_info = f", image={image_path.name}" if image_path is not None else ""
            self.get_logger().info(f"Mock cloud persisted {event.event_id} -> {event_path}{image_info}")
            return

        try:
            self._upload_to_aws(payload, image_bytes)
            self.get_logger().info(f"AWS persistence completed for {event.event_id}")
        except Exception as exc:  # pylint: disable=broad-except
            self.get_logger().warning(f"AWS persistence failed; falling back to local mock for {event.event_id}: {exc}")
            event_path, image_path = self._write_local_mock(payload, image_bytes)
            image_info = f", image={image_path.name}" if image_path is not None else ""
            self.get_logger().info(f"Fallback persistence stored {event.event_id} -> {event_path}{image_info}")


def main(args=None) -> None:
    rclpy.init(args=args)
    node = CloudNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.get_logger().info("Cloud node interrupted.")
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
