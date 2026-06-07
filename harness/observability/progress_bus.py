from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any

# session_id -> list of progress dicts (for SSE); also asyncio.Queue per waiter
_queues: dict[str, asyncio.Queue] = {}
_buffers: dict[str, list[dict[str, Any]]] = defaultdict(list)


def record_progress(session_id: str, event: dict[str, Any]) -> None:
    if event.get("name") != "harness.rag.stage":
        return
    sid = event.get("session_id") or session_id
    payload = event.get("payload") or {}
    row = {
        "stage": payload.get("stage"),
        "message": payload.get("message"),
        "ts": event.get("ts"),
    }
    session_id = sid or session_id
    _buffers[session_id].append(row)
    q = _queues.get(session_id)
    if q is not None:
        try:
            q.put_nowait(row)
        except asyncio.QueueFull:
            pass


def drain_progress(session_id: str) -> list[dict[str, Any]]:
    rows = list(_buffers.get(session_id, []))
    _buffers[session_id] = []
    return rows


def subscribe_progress(session_id: str) -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue(maxsize=64)
    _queues[session_id] = q
    for row in _buffers.get(session_id, []):
        try:
            q.put_nowait(row)
        except asyncio.QueueFull:
            break
    return q


def unsubscribe_progress(session_id: str) -> None:
    _queues.pop(session_id, None)