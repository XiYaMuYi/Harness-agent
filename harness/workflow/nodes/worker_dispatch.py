from __future__ import annotations

from harness.state.schema import HarnessState
from harness.workflow.context import WorkflowDeps

async def worker_dispatch(state: HarnessState, deps: WorkflowDeps) -> dict:
    plan = state.get("plan") or {}
    worker_id = plan.get("worker_id") or "echo_worker"
    skill = deps.skills.get(worker_id)
    if not skill:
        return {"output": {"assistant_message": f"未知 Worker: {worker_id}"}}
    return await skill(state)