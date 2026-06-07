from __future__ import annotations

from typing import Any

from harness.workflow.context import WorkflowDeps


def emit_rag_progress(
    deps: WorkflowDeps,
    state: dict[str, Any],
    stage: str,
    message: str,
    **extra: Any,
) -> None:
    """User-visible RAG progress (CLI -v / future SSE). Not the final assistant answer."""
    obs = state.get("obs") or {}
    meta = state.get("meta") or {}
    deps.emitter.emit(
        "harness.rag.stage",
        trace_id=obs.get("trace_id", ""),
        run_id=meta.get("run_id"),
        session_id=meta.get("session_id"),
        stage=stage,
        message=message,
        **extra,
    )