from __future__ import annotations

from harness.state.schema import HarnessState
from harness.workflow.context import WorkflowDeps
from harness.workflow.planning import run_plan

async def plan_node(state: HarnessState, deps: WorkflowDeps) -> dict:
    return await run_plan(state, deps)