from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Protocol


def _ts() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class HarnessEvent:
    name: str
    trace_id: str
    run_id: str | None = None
    session_id: str | None = None
    node: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ts": _ts(),
            "name": self.name,
            "trace_id": self.trace_id,
            "run_id": self.run_id,
            "session_id": self.session_id,
            "node": self.node,
            "payload": self.payload,
        }


class EventSink(Protocol):
    async def write(self, event: dict[str, Any]) -> None: ...


class EventEmitter:
    def __init__(self, sink: EventSink | None = None) -> None:
        self._sink = sink
        self._buffer: list[dict[str, Any]] = []

    def emit(
        self,
        name: str,
        *,
        trace_id: str,
        run_id: str | None = None,
        session_id: str | None = None,
        node: str | None = None,
        **payload: Any,
    ) -> dict[str, Any]:
        ev = HarnessEvent(
            name=name,
            trace_id=trace_id,
            run_id=run_id,
            session_id=session_id,
            node=node,
            payload=payload,
        ).to_dict()
        self._buffer.append(ev)
        return ev

    @property
    def buffer(self) -> list[dict[str, Any]]:
        return list(self._buffer)

    def clear_buffer(self) -> None:
        self._buffer.clear()

    async def flush(self) -> None:
        """Write buffered events to sink. Does not clear buffer (turn() / eval read events after run)."""
        if not self._sink:
            return
        for ev in self._buffer:
            await self._sink.write(ev)

    async def flush_one(self, event: dict[str, Any]) -> None:
        if self._sink:
            await self._sink.write(event)