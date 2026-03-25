from __future__ import annotations

import json
from typing import Any, Dict

from app.agents.langchain_agent import ToolEnabledAgent
from app.core.config import Settings
from app.tools.security_tools import risk_policy_lookup


class AnalysisAgent:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._agent = ToolEnabledAgent(
            name="analysis_agent",
            system_prompt=(
                "You are the Analysis Agent. Evaluate risk from interpreted monitoring data. "
                "Use tools for policy lookup and return strict JSON with risk_score, confidence, and reason."
            ),
            tools=[risk_policy_lookup],
            settings=settings,
            fallback=self._fallback,
        )

    def _fallback(self, text_input: str) -> Dict[str, Any]:
        data: Dict[str, Any]
        try:
            parsed = json.loads(text_input)
            data = parsed if isinstance(parsed, dict) else {"message": text_input}
        except json.JSONDecodeError:
            data = {"message": text_input}

        keywords = {str(token).lower() for token in data.get("keywords", [])}
        message = str(data.get("message", "")).lower()
        sensor_score = float(data.get("sensor_score", 0.0))

        score = sensor_score
        reason = "No suspicious indicators."
        if any(token in message for token in ["intrusion", "weapon", "forced", "attack"]):
            score = max(score, 0.9)
            reason = "Critical behavior signal detected in natural language."
        elif keywords.intersection({"running", "anomaly", "unauthorized", "crowd", "trespass"}):
            score = max(score, 0.62)
            reason = "Behavioral anomaly with moderate risk."
        elif sensor_score > 0.45:
            reason = "Sensor score above normal operating baseline."

        return {
            "risk_score": max(0.0, min(1.0, score)),
            "confidence": max(0.5, min(0.95, 0.55 + (score * 0.35))),
            "reason": reason,
        }

    async def run(self, interpreted_data: Dict[str, Any]) -> Dict[str, Any]:
        payload = json.dumps(interpreted_data, ensure_ascii=True)
        output = await self._agent.run(payload)
        if "risk_score" in output and "confidence" in output:
            return output

        raw_output = str(output.get("raw_output", "")).strip()
        try:
            parsed = json.loads(raw_output)
            if isinstance(parsed, dict) and "risk_score" in parsed:
                parsed["confidence"] = float(parsed.get("confidence", 0.75))
                parsed["reason"] = str(parsed.get("reason", "Risk estimated by LLM analysis."))
                return parsed
        except json.JSONDecodeError:
            pass
        return self._fallback(payload)
