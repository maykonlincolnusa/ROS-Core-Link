from __future__ import annotations

import math

from intelligent_security_system.utils.event_utils import clamp


class SimpleThreatModel:
    """Small deterministic logistic model for runtime inference without external files."""

    def __init__(self) -> None:
        self.bias = -2.1
        self.weights = {
            "average_confidence": 2.5,
            "average_motion": 1.8,
            "normalized_count": 1.2,
            "pipeline_threat": 1.4,
            "provisional_flag": 0.6,
        }

    def predict_proba(
        self,
        average_confidence: float,
        average_motion: float,
        detection_count: int,
        pipeline_threat: float,
        provisional_suspicious: bool,
    ) -> float:
        normalized_count = clamp(detection_count / 5.0)
        weighted_sum = (
            self.bias
            + self.weights["average_confidence"] * clamp(average_confidence)
            + self.weights["average_motion"] * clamp(average_motion)
            + self.weights["normalized_count"] * normalized_count
            + self.weights["pipeline_threat"] * clamp(pipeline_threat)
            + self.weights["provisional_flag"] * (1.0 if provisional_suspicious else 0.0)
        )
        return clamp(1.0 / (1.0 + math.exp(-weighted_sum)))
