#!/usr/bin/env python3
from __future__ import annotations

import rclpy
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy

from intelligent_security_system.msg import SecurityEvent
from intelligent_security_system.srv import SecurityDecision
from intelligent_security_system.utils.event_utils import clamp, severity_from_score
from intelligent_security_system.utils.threat_model import SimpleThreatModel


class DecisionNode(Node):
    def __init__(self) -> None:
        super().__init__("decision_node")

        self.declare_parameters(
            namespace="",
            parameters=[
                ("suspicious_threshold", 0.6),
                ("use_ml_model", True),
                ("debug_mode", False),
            ],
        )

        event_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=20,
            reliability=ReliabilityPolicy.RELIABLE,
        )

        self.subscription = self.create_subscription(SecurityEvent, "/processed_events", self.event_callback, event_qos)
        self.service = self.create_service(SecurityDecision, "/security_decision", self.handle_security_decision)
        self.model = SimpleThreatModel()
        self.latest_event_id = ""
        self.debug_mode = bool(self.get_parameter("debug_mode").value)
        self.get_logger().info("Decision node ready on /security_decision")

    def event_callback(self, msg: SecurityEvent) -> None:
        self.latest_event_id = msg.event_id
        if self.debug_mode:
            self.get_logger().debug(
                f"Observed processed event {msg.event_id} with threat={msg.threat_score:.2f} and count={msg.detection_count}"
            )

    def handle_security_decision(
        self, request: SecurityDecision.Request, response: SecurityDecision.Response
    ) -> SecurityDecision.Response:
        try:
            normalized_count = clamp(request.detection_count / 4.0)
            rule_score = clamp(
                (0.35 * request.average_confidence)
                + (0.20 * request.average_motion)
                + (0.25 * request.threat_score)
                + (0.15 * normalized_count)
                + (0.05 if request.provisional_suspicious else 0.0)
            )

            ml_score = self.model.predict_proba(
                average_confidence=request.average_confidence,
                average_motion=request.average_motion,
                detection_count=request.detection_count,
                pipeline_threat=request.threat_score,
                provisional_suspicious=request.provisional_suspicious,
            )
            final_score = clamp((0.55 * rule_score) + (0.45 * ml_score)) if bool(
                self.get_parameter("use_ml_model").value
            ) else rule_score

            suspicious = final_score >= float(self.get_parameter("suspicious_threshold").value)
            severity = severity_from_score(final_score if suspicious else max(final_score - 0.05, 0.0))
            rationale = (
                f"event_id={request.event_id}, rule_score={rule_score:.2f}, ml_score={ml_score:.2f}, "
                f"count={request.detection_count}, pipeline_threat={request.threat_score:.2f}"
            )

            response.suspicious = bool(suspicious)
            response.final_score = float(final_score)
            response.severity = severity
            response.rationale = rationale

            self.get_logger().info(
                f"Decision served for {request.event_id}: suspicious={suspicious}, final_score={final_score:.2f}, "
                f"severity={severity}"
            )
            return response
        except Exception as exc:  # pylint: disable=broad-except
            self.get_logger().error(f"Decision service failed: {exc}")
            response.suspicious = False
            response.final_score = 0.0
            response.severity = "normal"
            response.rationale = f"fallback_due_to_error: {exc}"
            return response


def main(args=None) -> None:
    rclpy.init(args=args)
    node = DecisionNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.get_logger().info("Decision node interrupted.")
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
