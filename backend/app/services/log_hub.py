from __future__ import annotations

import asyncio
from typing import Set

from fastapi import WebSocket

from app.models.schemas import StreamLog


class LogHub:
    def __init__(self) -> None:
        self._connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections.add(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections.discard(websocket)

    async def broadcast(self, item: StreamLog) -> None:
        payload = item.model_dump(mode="json")
        async with self._lock:
            clients = list(self._connections)
        stale: Set[WebSocket] = set()
        for websocket in clients:
            try:
                await websocket.send_json(payload)
            except Exception:
                stale.add(websocket)
        if stale:
            async with self._lock:
                for websocket in stale:
                    self._connections.discard(websocket)
