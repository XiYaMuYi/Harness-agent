from __future__ import annotations

from harness.state.schema import HarnessState
from harness.workflow.context import WorkflowDeps

async def observe_emit(state: HarnessState, deps: WorkflowDeps) -> dict:
    obs = state.get("obs") or {}
    meta = state.get("meta") or {}
    control = dict(state.get("control") or {})
    control["phase"] = "done"
    deps.emitter.emit(
        "harness.run.end",
        trace_id=obs.get("trace_id", ""),
        run_id=meta.get("run_id"),
        session_id=meta.get("session_id"),
        halt_reason=control.get("halt_reason"),
    )
    await deps.emitter.flush()
    return {"control": control}