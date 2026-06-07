from __future__ import annotations

from typing import Any

from harness.state.schema import HarnessState
from harness.state.merge import merge_state

_PREVIEW = 8000


def _t(s: str, n: int = _PREVIEW) -> str:
    s = s or ""
    return s if len(s) <= n else s[:n] + "…"


def turn_root_inputs(state: HarnessState) -> dict[str, Any]:
    p = state.get("perception") or {}
    m = state.get("meta") or {}
    return {
        "user_message": p.get("last_user_message") or "",
        "session_id": m.get("session_id"),
        "run_id": m.get("run_id"),
        "trace_id": (state.get("obs") or {}).get("trace_id"),
    }


def turn_root_outputs(final: HarnessState) -> dict[str, Any]:
    o = final.get("output") or {}
    pl = final.get("plan") or {}
    mem = final.get("memory_refs") or {}
    return {
        "assistant_message": o.get("assistant_message") or "",
        "chosen_route": pl.get("chosen_route"),
        "memory_snapshot_used": _t(mem.get("summary_snapshot") or "", 1500),
        "halt_reason": (final.get("control") or {}).get("halt_reason"),
    }


def node_inputs(node_name: str, state: HarnessState) -> dict[str, Any]:
    p = state.get("perception") or {}
    m = state.get("meta") or {}
    mem = state.get("memory_refs") or {}
    plan = state.get("plan") or {}
    base: dict[str, Any] = {
        "node": node_name,
        "user_message": p.get("last_user_message") or "",
        "session_id": m.get("session_id"),
    }
    if node_name == "memory_recall":
        base["memory_before_chars"] = len(mem.get("summary_snapshot") or "")
    if node_name in ("plan", "respond", "self_check"):
        base["memory_snapshot"] = _t(mem.get("summary_snapshot") or "", 2000)
    if node_name == "respond":
        base["chosen_route"] = plan.get("chosen_route")
    if node_name == "memory_write":
        base["assistant_draft"] = _t((state.get("output") or {}).get("assistant_message") or "")
    return base


def node_outputs(node_name: str, state: HarnessState, partial: dict[str, Any]) -> dict[str, Any]:
    merged: HarnessState = merge_state(state, partial)  # type: ignore[assignment]
    p = merged.get("perception") or {}
    mem = merged.get("memory_refs") or {}
    out = merged.get("output") or {}
    plan = merged.get("plan") or {}
    verify = merged.get("verify") or {}
    react = merged.get("react") or {}
    act = merged.get("act") or {}

    o: dict[str, Any] = {"node": node_name}
    if node_name == "perceive":
        o["normalized_input"] = p.get("normalized_input")
    if node_name == "memory_recall":
        o["summary_snapshot"] = _t(mem.get("summary_snapshot") or "", 4000)
        o["recalled_count"] = len(mem.get("recalled_keys") or [])
    if node_name == "plan":
        o["chosen_route"] = plan.get("chosen_route")
        o["plan_steps"] = plan.get("plan_steps")
        o["worker_id"] = plan.get("worker_id")
    if node_name == "respond":
        o["assistant_message"] = _t(out.get("assistant_message") or "", 4000)
    if node_name == "memory_write":
        o["persisted_user"] = bool(p.get("last_user_message"))
        o["persisted_assistant"] = bool(out.get("assistant_message"))
    if node_name == "self_check":
        o["check_passed"] = verify.get("check_passed")
        o["check_issues"] = verify.get("check_issues")
    if node_name in ("react_thought", "thought"):
        o["thought"] = _t(react.get("thought") or "")
        o["action"] = react.get("action")
    if node_name in ("react_tool_execute", "tool_execute"):
        calls = act.get("tool_calls") or []
        if calls:
            o["last_tool"] = calls[-1]
    if node_name in ("react_observation", "observation"):
        o["observation"] = _t(react.get("observation") or "")
        o["assistant_message"] = _t(out.get("assistant_message") or "", 2000)
    return o