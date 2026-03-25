from __future__ import annotations

import json
from typing import Any, Dict

from app.agents.langchain_agent import ToolEnabledAgent
from app.core.config import Settings
from app.tools.security_tools import normalize_event


class PerceptionAgent:
    def __init__(self, settings: Settings) -> None:
        self._agent = ToolEnabledAgent(
            name="perception_agent",
            system_prompt=(
                "You are the Perception Agent. Use tools to normalize incoming monitoring events. "
                "Return concise structured JSON describing interpreted fields and confidence."
            ),
            tools=[normalize_event],
            settings=settings,
            fallback=self._fallback,
        )

    def _fallback(self, text_input: str) -> Dict[str, Any]:
        raw = {"message": text_input}
        try:
            maybe_json = json.loads(text_input)
            if isinstance(maybe_json, dict):
                raw = maybe_json
        except json.JSONDecodeError:
            pass

        message = str(raw.get("message") or raw.get("text") or text_input)
        interpreted = {
            "interpreted_data": {
                "message": message,
                "zone": raw.get("zone", "unknown"),
                "camera_id": raw.get("camera_id", "n/a"),
                "sensor_score": float(raw.get("sensor_score", raw.get("threat_score", 0.0))),
                "keywords": [token for token in message.lower().split() if len(token) > 3],
            },
            "confidence": 0.78,
        }
        return interpreted

    async def run(self, raw_event: Dict[str, Any]) -> Dict[str, Any]:
        payload = json.dumps(raw_event, ensure_ascii=True)
        output = await self._agent.run(payload)
        if "interpreted_data" in output:
            return output

        raw_output = str(output.get("raw_output", "")).strip()
        try:
            parsed = json.loads(raw_output)
            if isinstance(parsed, dict) and "message" in parsed:
                return {"interpreted_data": parsed, "confidence": 0.82}
        except json.JSONDecodeError:
            pass
        return self._fallback(payload)
