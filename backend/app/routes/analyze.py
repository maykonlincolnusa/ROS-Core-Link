from __future__ import annotations

from fastapi import APIRouter, Depends

from app.models.schemas import AnalyzeRequest, ApiEnvelope, EventInput
from app.routes.dependencies import get_orchestrator
from app.services.orchestrator import DecisionOrchestrator

router = APIRouter(tags=["analysis"])


@router.post("/analyze", response_model=ApiEnvelope)
async def analyze(payload: AnalyzeRequest, orchestrator: DecisionOrchestrator = Depends(get_orchestrator)) -> ApiEnvelope:
    event = EventInput(
        source="frontend",
        event_type="command_analysis",
        payload={"message": payload.text, **payload.context},
        metadata={"route": "/analyze"},
    )
    decision = await orchestrator.process_event(event)
    return ApiEnvelope(data=decision)
