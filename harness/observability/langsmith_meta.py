from __future__ import annotations

import os
from typing import Any

from harness.state.schema import HarnessState

# Max chars for text fields in LangSmith metadata (avoid huge payloads)
_PREVIEW = int(os.getenv("HARNESS_SMITH_PREVIEW_CHARS", "2500"))
_TRUNC = "…[truncated]"


def _trunc(s: str, limit: int = _PREVIEW) -> str:
    if not s:
        return ""
    if len(s) <= limit:
        return s
    return s[:limit] + _TRUNC


def is_smith_enabled() -> bool:
    v = os.getenv("LANGCHAIN_TRACING_V2", "").lower()
    return v in ("1", "true", "yes")


def annotate_current_run(
    metadata: dict[str, Any] | None = None,
    *,
    tags: list[str] | None = None,
    name_suffix: str | None = None,
    inputs: dict[str, Any] | None = None,
    outputs: dict[str, Any] | None = None,
) -> None:
    """Attach metadata/tags/inputs/outputs to the active LangSmith run (shows in list columns)."""
    if not is_smith_enabled():
        return
    try:
        from langsmith.run_helpers import get_current_run_tree

        run = get_current_run_tree()
        if run is None:
            return
        if metadata:
            existing = dict(run.metadata or {})
            for k, v in metadata.items():
                if v is not None:
                    existing[k] = v
            run.metadata = existing
        if tags:
            run.tags = list(dict.fromkeys(list(run.tags or []) + tags))
        if name_suffix and run.name:
            run.name = f"{run.name}|{name_suffix}"
        if inputs is not None:
            run.inputs = inputs
        if outputs is not None:
            run.outputs = outputs
    except Exception:
        pass


def _base_meta(state: HarnessState) -> dict[str, Any]:
    meta = state.get("meta") or {}
    obs = state.get("obs") or {}
    control = state.get("control") or {}
    return {
        "harness.schema_version": state.get("schema_version"),
        "harness.session_id": meta.get("session_id"),
        "harness.run_id": meta.get("run_id"),
        "harness.trace_id": obs.get("trace_id"),
        "harness.step_count": control.get("step_count"),
        "harness.phase": control.get("phase"),
        "harness.halt_reason": control.get("halt_reason"),
    }


def metadata_for_node(
    node_name: str,
    state: HarnessState,
    partial: dict[str, Any] | None = None,
    *,
    phase: str = "exit",
) -> dict[str, Any]:
    """Rich metadata per node for LangSmith UI (Inputs/Outputs tab + filter)."""
    partial = partial or {}
    merged_slices: dict[str, Any] = {}
    for key in (
        "perception",
        "plan",
        "memory_refs",
        "react",
        "act",
        "verify",
        "output",
        "control",
    ):
        base = dict(state.get(key) or {})  # type: ignore[arg-type]
        if key in partial and isinstance(partial[key], dict):
            base.update(partial[key])
        if base:
            merged_slices[key] = base

    out: dict[str, Any] = {
        **_base_meta(state),
        "harness.node": node_name,
        "harness.node_phase": phase,
    }

    perception = merged_slices.get("perception") or {}
    plan = merged_slices.get("plan") or {}
    memory = merged_slices.get("memory_refs") or {}
    output = merged_slices.get("output") or {}
    verify = merged_slices.get("verify") or {}
    react = merged_slices.get("react") or {}
    act = merged_slices.get("act") or {}
    control = merged_slices.get("control") or {}

    if perception:
        out["harness.user_message"] = _trunc(perception.get("last_user_message") or "")
        out["harness.normalized_input"] = _trunc(perception.get("normalized_input") or "")

    if plan:
        route = plan.get("chosen_route")
        out["harness.chosen_route"] = route
        out["harness.intent_label"] = plan.get("intent_label")
        out["harness.worker_id"] = plan.get("worker_id")
        out["harness.plan_steps"] = plan.get("plan_steps")
        out["harness.stop_tools"] = plan.get("stop_tools")

    if memory:
        keys = memory.get("recalled_keys") or []
        out["harness.memory.recalled_count"] = len(keys)
        out["harness.memory.recalled_keys"] = keys[:50]
        snap = memory.get("summary_snapshot") or ""
        out["harness.memory.summary_snapshot"] = _trunc(snap)
        out["harness.memory.summary_chars"] = len(snap)

    if output:
        out["harness.assistant_message"] = _trunc(output.get("assistant_message") or "")
        out["harness.assistant_message_chars"] = len(output.get("assistant_message") or "")

    if verify:
        out["harness.verify.passed"] = verify.get("check_passed")
        out["harness.verify.issues"] = verify.get("check_issues")
        out["harness.verify.sandbox_required"] = verify.get("sandbox_required")
        out["harness.verify.sandbox_skipped"] = verify.get("sandbox_skipped")

    if react:
        out["harness.react.turn"] = control.get("react_turn")
        out["harness.react.thought"] = _trunc(react.get("thought") or "")
        out["harness.react.action"] = react.get("action")
        out["harness.react.observation"] = _trunc(react.get("observation") or "")

    if act:
        calls = act.get("tool_calls") or []
        out["harness.act.tool_call_count"] = len(calls)
        if calls:
            last = calls[-1]
            out["harness.act.last_tool_id"] = last.get("tool_id")
            out["harness.act.last_tool_error"] = last.get("error")

    # Node-specific emphasis
    if node_name == "memory_recall" and phase == "exit":
        out["harness.memory.operation"] = "read"
    if node_name == "memory_write" and phase == "exit":
        out["harness.memory.operation"] = "write"
        out["harness.memory.wrote_user"] = bool(perception.get("last_user_message"))
        out["harness.memory.wrote_assistant"] = bool(output.get("assistant_message"))

    if node_name == "self_check" and phase == "exit":
        try:
            from harness.state.merge import merge_state
            from harness.workflow.edges import route_after_verify

            st = merge_state(state, partial)
            out["harness.routing.after_verify"] = route_after_verify(st)
        except Exception:
            pass

    if node_name == "plan" and phase == "exit":
        try:
            from harness.state.merge import merge_state
            from harness.workflow.edges import route_after_plan

            st = merge_state(state, partial)
            out["harness.routing.after_plan"] = route_after_plan(st)
        except Exception:
            pass

    return out


def tags_for_node(node_name: str, state: HarnessState, partial: dict[str, Any] | None = None) -> list[str]:
    tags = ["harness", f"node:{node_name}"]
    plan = (partial or {}).get("plan") or state.get("plan") or {}
    route = plan.get("chosen_route")
    if route:
        tags.append(f"route:{route}")
    meta = state.get("meta") or {}
    if meta.get("session_id"):
        tags.append("session")
    return tags


def run_config_for_turn(
    *,
    session_id: str,
    run_id: str,
    trace_id: str,
    user_message: str,
    deps: Any,
) -> dict[str, Any]:
    """LangGraph invoke config: metadata + tags visible on root run in Smith."""
    return {
        "configurable": {"deps": deps},
        "metadata": {
            "harness.session_id": session_id,
            "harness.run_id": run_id,
            "harness.trace_id": trace_id,
            "harness.user_message": _trunc(user_message),
        },
        "tags": ["harness", "harness.turn", "supervisor"],
        "run_name": f"harness.turn:{session_id[:8]}",
    }