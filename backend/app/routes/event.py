from __future__ import annotations

from fastapi import APIRouter, Depends

from app.models.schemas import ApiEnvelope, EventInput
from app.routes.dependencies import get_orchestrator
from app.services.orchestrator import DecisionOrchestrator
from app.services.ros_bridge import RosBridge

router = APIRouter(tags=["events"])


@router.post("/event", response_model=ApiEnvelope)
async def ingest_event(payload: EventInput, orchestrator: DecisionOrchestrator = Depends(get_orchestrator)) -> ApiEnvelope:
    decision = await orchestrator.process_event(payload)
    return ApiEnvelope(data=decision)


@router.post("/event/ros", response_model=ApiEnvelope)
async def ingest_ros_event(payload: dict, orchestrator: DecisionOrchestrator = Depends(get_orchestrator)) -> ApiEnvelope:
    mapped = RosBridge.to_platform_event(payload)
    event = EventInput(**mapped)
    decision = await orchestrator.process_event(event)
    return ApiEnvelope(data=decision)
