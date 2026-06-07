from __future__ import annotations

from pydantic import BaseModel, Field

from harness.state.schema import HarnessState
from harness.tools.registry import ToolRegistry


class VerifyResult(BaseModel):
    passed: bool
    issues: list[str] = Field(default_factory=list)
    severity: str = "info"


def run_self_check(state: HarnessState, tools: ToolRegistry) -> VerifyResult:
    issues: list[str] = []
    output = state.get("output") or {}
    msg = (output.get("assistant_message") or "").strip()
    if not msg:
        issues.append("assistant_message is empty")

    act = state.get("act") or {}
    for call in act.get("tool_calls") or []:
        tid = call.get("tool_id")
        if tid and not tools.has(tid):
            issues.append(f"unregistered tool_id: {tid}")

    control = state.get("control") or {}
    if int(control.get("step_count", 0)) > int(control.get("max_steps", 32)):
        issues.append("step_count exceeded max_steps")

    verify = state.get("verify") or {}
    if verify.get("sandbox_required") and not verify.get("sandbox_skipped") and not verify.get(
        "sandbox_result"
    ):
        if (output.get("assistant_message") or "").lower().find("sandbox") >= 0:
            issues.append("claims sandbox without sandbox_result")

    return VerifyResult(passed=len(issues) == 0, issues=issues, severity="error" if issues else "info")