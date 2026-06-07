from __future__ import annotations

from harness.state.schema import HarnessState
from harness.workflow.routing import should_use_rag_agent

def route_after_plan(state: HarnessState) -> str:
    plan = state.get("plan") or {}
    route = plan.get("chosen_route", "dialogue_only")
    if route == "need_tools":
        if should_use_rag_agent(state):
            return "rag_agent"
        if plan.get("multi_step"):
            return "react"
        return "tool_execute"
    if route == "delegate":
        return "worker"
    return "respond"

def route_after_verify(state: HarnessState) -> str:
    verify = state.get("verify") or {}
    control = state.get("control") or {}
    if verify.get("check_passed"):
        if verify.get("sandbox_required") and not verify.get("sandbox_skipped"):
            return "sandbox"
        return "memory_write"
    retries = int(control.get("retry_count", 0))
    max_retries = int(control.get("max_retries", 2))
    if retries < max_retries:
        return "retry_plan"
    control = dict(control)
    control["halt_reason"] = control.get("halt_reason") or "verify_failed"
    return "memory_write_fail"

def route_after_sandbox(state: HarnessState) -> str:
    return "memory_write"

def react_should_continue(state: HarnessState) -> str:
    plan = state.get("plan") or {}
    if plan.get("stop_tools"):
        return "end"
    control = state.get("control") or {}
    if int(control.get("react_turn", 0)) >= int(control.get("max_react_turns", 8)):
        return "end"
    react = state.get("react") or {}
    history = react.get("history") or []
    if history and plan.get("stop_tools"):
        return "end"
    # after one tool cycle in v1, always end
    if int(control.get("react_turn", 0)) >= 1 and react.get("observation"):
        return "end"
    return "continue"

def increment_retry(state: HarnessState) -> dict:
    control = dict(state.get("control") or {})
    control["retry_count"] = int(control.get("retry_count", 0)) + 1
    return {"control": control}