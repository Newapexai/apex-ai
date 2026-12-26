"""In-process event bus behind the browser's live connection."""

import asyncio
from typing import Any

from .clock import now


class EventBus:
    def __init__(self, size: int = 100):
        self._size = size
        self._listeners: set[asyncio.Queue[dict[str, Any]]] = set()

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(self._size)
        self._listeners.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[dict[str, Any]]) -> None:
        self._listeners.discard(queue)

    def publish(self, topic: str, data: dict[str, Any] | None = None) -> None:
        """Never blocks. A listener that cannot keep up loses its oldest event."""
        event = {"topic": topic, "ts": now(), "data": data or {}}
        for queue in self._listeners:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(event)
