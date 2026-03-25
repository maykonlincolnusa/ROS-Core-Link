#!/usr/bin/env python3
from __future__ import annotations

from typing import Dict

import rclpy
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from rclpy.task import Future

from intelligent_security_system.msg import SecurityEvent
from intelligent_security_system.srv import SecurityDecision


class ControlNode(Node):
    def __init__(self) -> None:
        super().__init__("control_node")

        self.declare_parameters(
            namespace="",
            parameters=[
                ("service_wait_sec", 2.0),
                ("debug_mode", False),
            ],
        )

        event_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=20,
            reliability=ReliabilityPolicy.RELIABLE,
        )

        self.subscription = self.create_subscription(SecurityEvent, "/processed_events", self.event_callback, event_qos)
        self.client = self.create_client(SecurityDecision, "/security_decision")
        self.pending: Dict[Future, str] = {}
        self.debug_mode = bool(self.get_parameter("debug_mode").value)
        self.get_logger().info("Control node started.")

    def event_callback(self, msg: SecurityEvent) -> None:
        try:
            wait_sec = float(self.get_parameter("service_wait_sec").value)
            if not self.client.wait_for_service(timeout_sec=wait_sec):
                self.get_logger().warning("Decision service unavailable; skipping control action.")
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
            self.pending[future] = msg.event_id
            future.add_done_callback(self.handle_decision_response)

            if self.debug_mode:
                self.get_logger().debug(f"Decision requested for {msg.event_id}")
        except Exception as exc:  # pylint: disable=broad-except
            self.get_logger().error(f"Control request failed: {exc}")

    def handle_decision_response(self, future: Future) -> None:
        event_id = self.pending.pop(future, "unknown")
        try:
            response = future.result()
            if response.suspicious:
                self.get_logger().error(
                    f"🚨 ALERT TRIGGERED | event_id={event_id} | severity={response.severity} "
                    f"| final_score={response.final_score:.2f} | rationale={response.rationale}"
                )
            else:
                self.get_logger().info(
                    f"✅ NORMAL STATE | event_id={event_id} | severity={response.severity} "
                    f"| final_score={response.final_score:.2f}"
                )
        except Exception as exc:  # pylint: disable=broad-except
            self.get_logger().error(f"Decision response handling failed for {event_id}: {exc}")


def main(args=None) -> None:
    rclpy.init(args=args)
    node = ControlNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.get_logger().info("Control node interrupted.")
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
