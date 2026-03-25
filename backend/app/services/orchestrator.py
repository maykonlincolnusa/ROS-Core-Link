from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from app.agents.action_agent import ActionAgent
from app.agents.analysis_agent import AnalysisAgent
from app.agents.decision_agent import DecisionAgent
from app.agents.perception_agent import PerceptionAgent
from app.core.config import Settings
from app.models.schemas import AgentTrace, DecisionResponse, DecisionStatus, EventInput, StoredEvent, StreamLog, StructuredDecision
from app.services.event_store import EventStore
from app.services.log_hub import LogHub


class DecisionOrchestrator:
    def __init__(self, settings: Settings, event_store: EventStore, log_hub: LogHub) -> None:
        self.settings = settings
        self.event_store = event_store
        self.log_hub = log_hub

        self.perception = PerceptionAgent(settings)
        self.analysis = AnalysisAgent(settings)
        self.decision = DecisionAgent(settings)
        self.action = ActionAgent(settings)

    async def _emit(self, level: str, message: str, context: Dict[str, Any]) -> None:
        await self.log_hub.broadcast(
            StreamLog(
                timestamp=datetime.now(timezone.utc),
                level=level,
                message=message,
                context=context,
            )
        )

    async def process_event(self, event: EventInput) -> DecisionResponse:
        event_id = str(uuid.uuid4())
        traces: List[AgentTrace] = []

        perception_out = await self.perception.run(event.payload)
        traces.append(AgentTrace(agent="perception_agent", input=event.payload, output=perception_out))

        analysis_in = perception_out.get("interpreted_data", {})
        analysis_out = await self.analysis.run(analysis_in)
        traces.append(AgentTrace(agent="analysis_agent", input=analysis_in, output=analysis_out))

        decision_out = await self.decision.run(analysis_out)
        traces.append(AgentTrace(agent="decision_agent", input=analysis_out, output=decision_out))

        status_raw = str(decision_out.get("status", "NORMAL")).upper()
        status = DecisionStatus.ALERT if status_raw == "ALERT" else DecisionStatus.NORMAL
        confidence = float(decision_out.get("confidence", analysis_out.get("confidence", 0.5)))
        reason = str(decision_out.get("reason", analysis_out.get("reason", "No reason available")))
        zone = str(analysis_in.get("zone", event.payload.get("zone", "unknown")))

        action_input = {
            "status": status.value,
            "confidence": confidence,
            "reason": reason,
            "zone": zone,
        }
        action_out = await self.action.run(action_input)
        traces.append(AgentTrace(agent="action_agent", input=action_input, output=action_out))
        message = str(action_out.get("message", "No action message generated."))

        decision = StructuredDecision(status=status, confidence=max(0.0, min(1.0, confidence)), reason=reason)
        stored = StoredEvent(event_id=event_id, event=event, decision=decision, message=message)
        self.event_store.append(stored)

        await self._emit(
            level="INFO" if status == DecisionStatus.NORMAL else "WARNING",
            message="Decision pipeline completed.",
            context={
                "event_id": event_id,
                "status": decision.status.value,
                "confidence": decision.confidence,
                "reason": decision.reason,
            },
        )

        return DecisionResponse(decision=decision, message=message, event_id=event_id, traces=traces)
