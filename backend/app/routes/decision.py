from __future__ import annotations

from fastapi import APIRouter, Depends

from app.models.schemas import ApiEnvelope, DecisionRequest, EventInput
from app.routes.dependencies import get_orchestrator
from app.services.orchestrator import DecisionOrchestrator

router = APIRouter(tags=["decisions"])


@router.post("/decision", response_model=ApiEnvelope)
async def direct_decision(
    payload: DecisionRequest, orchestrator: DecisionOrchestrator = Depends(get_orchestrator)
) -> ApiEnvelope:
    event = EventInput(
        source="api",
        event_type="direct_decision",
        payload={
            "message": payload.reason,
            "sensor_score": payload.risk_score,
            **payload.interpreted_data,
        },
        metadata={"route": "/decision"},
    )
    decision = await orchestrator.process_event(event)
    return ApiEnvelope(data=decision)
