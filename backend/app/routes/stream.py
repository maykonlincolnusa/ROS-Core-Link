from __future__ import annotations

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from app.routes.dependencies import get_event_store, get_log_hub
from app.services.event_store import EventStore
from app.services.log_hub import LogHub

router = APIRouter(tags=["stream"])


@router.websocket("/ws/logs")
async def websocket_logs(
    websocket: WebSocket,
    log_hub: LogHub = Depends(get_log_hub),
    event_store: EventStore = Depends(get_event_store),
) -> None:
    await log_hub.connect(websocket)
    try:
        for item in event_store.latest(limit=15):
            await websocket.send_json(
                {
                    "timestamp": item.created_at.isoformat(),
                    "level": "HISTORY",
                    "message": item.message,
                    "context": {
                        "event_id": item.event_id,
                        "status": item.decision.status.value,
                        "confidence": item.decision.confidence,
                    },
                }
            )
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await log_hub.disconnect(websocket)
