from __future__ import annotations

from typing import Any, Dict


class RosBridge:
    """Lightweight adapter to map ROS-origin events to platform schema."""

    @staticmethod
    def to_platform_event(payload: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "source": "ros2",
            "event_type": payload.get("event_type", "ros2_event"),
            "payload": {
                "message": payload.get("summary", payload.get("message", "")),
                "zone": payload.get("zone", payload.get("frame_id", "unknown")),
                "camera_id": payload.get("camera_id", payload.get("source", "ros_node")),
                "sensor_score": payload.get("threat_score", payload.get("score", 0.0)),
                "raw": payload,
            },
            "metadata": {"bridge": "http_adapter"},
        }
