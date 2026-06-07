from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class FileJsonlSink:
    def __init__(self, path: str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    async def write(self, event: dict[str, Any]) -> None:
        line = json.dumps(event, ensure_ascii=False) + "\n"
        with self.path.open("a", encoding="utf-8") as f:
            f.write(line)


class ConsoleSink:
    async def write(self, event: dict[str, Any]) -> None:
        name = event.get("name", "?")
        node = event.get("node")
        suffix = f" [{node}]" if node else ""
        payload = event.get("payload") or {}
        if name == "harness.rag.stage":
            msg = payload.get("message", "")
            print(f"  [RAG] {msg}")
            return
        brief = ""
        if "route" in payload:
            brief = f" route={payload['route']}"
        elif "message_preview" in payload:
            brief = f" {payload['message_preview']!r}"
        print(f"  · {name}{suffix}{brief}")


class ProgressBusSink:
    """Feed harness.rag.stage into progress_bus for SSE."""

    def __init__(self, session_id: str) -> None:
        self.session_id = session_id

    async def write(self, event: dict[str, Any]) -> None:
        from harness.observability.progress_bus import record_progress

        record_progress(self.session_id, event)