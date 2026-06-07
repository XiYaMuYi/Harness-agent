from __future__ import annotations

from harness.state.schema import HarnessState
from harness.verify.self_check import run_self_check
from harness.workflow.context import WorkflowDeps

async def self_check_node(state: HarnessState, deps: WorkflowDeps) -> dict:
    result = run_self_check(state, deps.tools)
    verify = dict(state.get("verify") or {})
    verify["check_passed"] = result.passed
    verify["check_issues"] = result.issues
    partial: dict = {"verify": verify}
    control = dict(state.get("control") or {})
    if not result.passed and int(control.get("retry_count", 0)) >= int(
        control.get("max_retries", 2)
    ):
        control["halt_reason"] = control.get("halt_reason") or "verify_failed"
        partial["control"] = control
    deps.emitter.emit(
        "harness.verify.result",
        trace_id=(state.get("obs") or {}).get("trace_id", ""),
        run_id=(state.get("meta") or {}).get("run_id"),
        passed=result.passed,
        issues=result.issues,
    )
    return partial