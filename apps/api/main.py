"""
Harness FastAPI — thin shell over HarnessRuntime (M7).
SSE: event progress (RAG 自然语言) + event result (助手正文).
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from typing import Any

from dotenv import load_dotenv

load_dotenv()

# repo root on path when uvicorn apps.api.main:app
_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from harness.observability.progress_bus import drain_progress, subscribe_progress, unsubscribe_progress
from harness.observability.sinks import ProgressBusSink
from harness.runtime import HarnessRuntime

app = FastAPI(title="Harness Agent API", version="0.1.0")
_runtime: HarnessRuntime | None = None


def get_runtime() -> HarnessRuntime:
    global _runtime
    if _runtime is None:
        _runtime = HarnessRuntime(console_events=False)
    return _runtime


class TurnRequest(BaseModel):
    message: str = Field(..., min_length=1)
    session_id: str | None = None


class TurnResponse(BaseModel):
    session_id: str
    assistant_message: str
    chosen_route: str | None
    tool_id: str | None = None
    trace_id: str
    progress: list[dict[str, Any]] = Field(default_factory=list)


@app.post("/v1/sessions")
async def create_session() -> dict[str, str]:
    rt = get_runtime()
    sid = await rt.create_session()
    return {"session_id": sid}


@app.post("/v1/turn", response_model=TurnResponse)
async def turn(req: TurnRequest) -> TurnResponse:
    rt = get_runtime()
    sid = req.session_id or await rt.create_session()
    progress = drain_progress(sid)
    result = await rt.turn(sid, req.message)
    progress.extend(drain_progress(sid))
    return TurnResponse(
        session_id=sid,
        assistant_message=result.assistant_message,
        chosen_route=result.chosen_route,
        tool_id=result.tool_id,
        trace_id=result.trace_id,
        progress=progress,
    )


@app.post("/v1/turn/stream")
async def turn_stream(req: TurnRequest):
    rt = get_runtime()
    sid = req.session_id or await rt.create_session()

    async def event_gen():
        q = subscribe_progress(sid)
        turn_task = asyncio.create_task(rt.turn(sid, req.message))
        try:
            while not turn_task.done():
                try:
                    row = await asyncio.wait_for(q.get(), timeout=0.25)
                    yield f"event: progress\ndata: {json.dumps(row, ensure_ascii=False)}\n\n"
                except asyncio.TimeoutError:
                    continue
            while not q.empty():
                row = q.get_nowait()
                yield f"event: progress\ndata: {json.dumps(row, ensure_ascii=False)}\n\n"
            result = await turn_task
            payload = {
                "session_id": sid,
                "assistant_message": result.assistant_message,
                "chosen_route": result.chosen_route,
                "tool_id": result.tool_id,
                "trace_id": result.trace_id,
            }
            yield f"event: result\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
        finally:
            unsubscribe_progress(sid)
            drain_progress(sid)

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("apps.api.main:app", host="0.0.0.0", port=int(os.getenv("HARNESS_API_PORT", "8787")), reload=False)