from __future__ import annotations

import json
from typing import Any, Dict

from app.agents.langchain_agent import ToolEnabledAgent
from app.core.config import Settings
from app.tools.security_tools import build_action_message


class ActionAgent:
    def __init__(self, settings: Settings) -> None:
        self._agent = ToolEnabledAgent(
            name="action_agent",
            system_prompt=(
                "You are the Action Agent. Produce a concise operations message from decision payload. "
                "Use tools when useful and keep message actionable."
            ),
            tools=[build_action_message],
            settings=settings,
            fallback=self._fallback,
        )

    def _fallback(self, text_input: str) -> Dict[str, Any]:
        payload: Dict[str, Any]
        try:
            parsed = json.loads(text_input)
            payload = parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            payload = {}

        status = str(payload.get("status", "NORMAL")).upper()
        confidence = float(payload.get("confidence", 0.5))
        reason = str(payload.get("reason", "No reason provided"))
        zone = str(payload.get("zone", "unknown"))
        if status == "ALERT":
            message = (
                f"[ALERT] Suspicious activity detected in zone {zone}. "
                f"confidence={confidence:.2f}. reason={reason}. Trigger incident workflow."
            )
        else:
            message = (
                f"[NORMAL] Zone {zone} operating within baseline. "
                f"confidence={confidence:.2f}. reason={reason}."
            )
        return {"message": message}

    async def run(self, decision_input: Dict[str, Any]) -> Dict[str, Any]:
        payload = json.dumps(decision_input, ensure_ascii=True)
        output = await self._agent.run(payload)
        if "message" in output:
            return output

        raw_output = str(output.get("raw_output", "")).strip()
        try:
            parsed = json.loads(raw_output)
            if isinstance(parsed, dict) and "message" in parsed:
                return {"message": str(parsed["message"])}
        except json.JSONDecodeError:
            pass
        return self._fallback(payload)
