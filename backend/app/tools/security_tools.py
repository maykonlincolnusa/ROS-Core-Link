from __future__ import annotations

import json
import re
from typing import Any, Dict, List

from langchain_core.tools import tool


def _safe_json(value: str) -> Dict[str, Any]:
    try:
        parsed = json.loads(value)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        return {"raw": value}
    return {"raw": value}


def _extract_keywords(text: str) -> List[str]:
    words = re.findall(r"[a-zA-Z0-9_]+", text.lower())
    return [word for word in words if len(word) > 3]


@tool
def normalize_event(payload_json: str) -> str:
    """Normalize raw event payload into consistent keys for downstream analysis."""
    payload = _safe_json(payload_json)
    message = str(payload.get("message") or payload.get("text") or payload.get("event") or "")
    sensor_score = float(payload.get("sensor_score", payload.get("threat_score", 0.0)))
    normalized = {
        "message": message,
        "zone": payload.get("zone", "unknown"),
        "camera_id": payload.get("camera_id", "n/a"),
        "sensor_score": max(0.0, min(1.0, sensor_score)),
        "keywords": _extract_keywords(message),
        "raw": payload,
    }
    return json.dumps(normalized, ensure_ascii=True)


@tool
def risk_policy_lookup(policy_input_json: str) -> str:
    """Apply deterministic policy mapping from keywords and sensor score to risk score and rationale."""
    data = _safe_json(policy_input_json)
    keywords = {str(item).lower() for item in data.get("keywords", [])}
    score = float(data.get("sensor_score", 0.0))

    high_risk_terms = {"intrusion", "weapon", "forced", "fire", "explosion", "attack"}
    medium_risk_terms = {"running", "crowd", "noise", "anomaly", "unauthorized", "trespass"}

    if keywords.intersection(high_risk_terms):
        score = max(score, 0.88)
        reason = "High-risk pattern found in event keywords."
    elif keywords.intersection(medium_risk_terms):
        score = max(score, 0.62)
        reason = "Medium-risk behavioral anomaly detected."
    elif score > 0.45:
        reason = "Sensor score above normal baseline."
    else:
        reason = "No suspicious indicators detected."

    output = {"risk_score": max(0.0, min(1.0, score)), "reason": reason}
    return json.dumps(output, ensure_ascii=True)


@tool
def build_action_message(action_input_json: str) -> str:
    """Build an operator-facing action message based on status, confidence, and reason."""
    data = _safe_json(action_input_json)
    status = str(data.get("status", "NORMAL")).upper()
    confidence = float(data.get("confidence", 0.5))
    reason = str(data.get("reason", "No reason provided"))
    zone = str(data.get("zone", "unknown"))

    if status == "ALERT":
        message = f"[ALERT] Zone={zone} | confidence={confidence:.2f} | reason={reason}. Escalate to on-call team."
    else:
        message = f"[NORMAL] Zone={zone} | confidence={confidence:.2f} | reason={reason}. Continue monitoring."
    return json.dumps({"message": message}, ensure_ascii=True)
