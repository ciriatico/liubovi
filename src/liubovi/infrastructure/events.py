import asyncio
from collections.abc import Iterator
from contextlib import contextmanager

from liubovi.application.ports import Event

QUEUE_SIZE = 200


class InMemoryEventBus:
    """Delivers events to every open screen. Enough for a single process."""

    def __init__(self) -> None:
        self._queues: set[asyncio.Queue[Event]] = set()

    def publish(self, event: Event) -> None:
        for queue in self._queues:
            # A screen that stopped reading loses events and reloads when it reconnects.
            if not queue.full():
                queue.put_nowait(event)

    @contextmanager
    def subscribe(self) -> Iterator[asyncio.Queue[Event]]:
        queue: asyncio.Queue[Event] = asyncio.Queue(QUEUE_SIZE)
        self._queues.add(queue)
        try:
            yield queue
        finally:
            self._queues.discard(queue)
