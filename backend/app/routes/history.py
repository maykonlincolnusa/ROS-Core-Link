from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, Query

from app.models.schemas import StoredEvent
from app.routes.dependencies import get_event_store
from app.services.event_store import EventStore

router = APIRouter(tags=["history"])


@router.get("/events/latest", response_model=List[StoredEvent])
async def latest_events(
    limit: int = Query(default=20, ge=1, le=200),
    event_store: EventStore = Depends(get_event_store),
) -> List[StoredEvent]:
    return event_store.latest(limit=limit)
