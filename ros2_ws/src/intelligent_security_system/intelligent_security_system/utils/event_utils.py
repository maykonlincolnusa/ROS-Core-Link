from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any, Dict


def clamp(value: float, lower: float = 0.0, upper: float = 1.0) -> float:
    return max(lower, min(upper, float(value)))


def severity_from_score(score: float) -> str:
    score = clamp(score)
    if score >= 0.9:
        return "critical"
    if score >= 0.75:
        return "high"
    if score >= 0.55:
        return "elevated"
    if score >= 0.25:
        return "low"
    return "normal"


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def safe_json_dumps(payload: Dict[str, Any]) -> str:
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=True, sort_keys=True)


def safe_json_loads(raw: str) -> Dict[str, Any]:
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        return {"raw": raw}
    return {"raw": raw}


def sanitize_token(token: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_.-]+", "_", token).strip("_") or "unknown"
