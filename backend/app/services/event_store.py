from __future__ import annotations

from collections import deque
from typing import Deque, List

from app.models.schemas import StoredEvent


class EventStore:
    def __init__(self, max_size: int = 5000) -> None:
        self._events: Deque[StoredEvent] = deque(maxlen=max_size)

    def append(self, event: StoredEvent) -> None:
        self._events.append(event)

    def latest(self, limit: int = 50) -> List[StoredEvent]:
        size = max(1, min(limit, len(self._events)))
        return list(self._events)[-size:]
