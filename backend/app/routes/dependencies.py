from __future__ import annotations

from fastapi import Request

from app.services.event_store import EventStore
from app.services.log_hub import LogHub
from app.services.orchestrator import DecisionOrchestrator


def get_orchestrator(request: Request) -> DecisionOrchestrator:
    return request.app.state.orchestrator  # type: ignore[attr-defined]


def get_event_store(request: Request) -> EventStore:
    return request.app.state.event_store  # type: ignore[attr-defined]


def get_log_hub(request: Request) -> LogHub:
    return request.app.state.log_hub  # type: ignore[attr-defined]
