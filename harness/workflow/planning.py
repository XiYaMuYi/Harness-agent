from __future__ import annotations

from harness.capabilities.loader import load_capabilities
from harness.capabilities.registrar import get_plan_markers
from harness.state.schema import HarnessState

# Fallback when capabilities file missing
_BUILTIN_TOOL = ("/tool", "调用工具", "请调用工具", "ping", "工具 ping")
_BUILTIN_SKILL = ("/worker", "echo_worker", "委派")


def rule_plan(state: HarnessState) -> dict:
    text = (state.get("perception") or {}).get("normalized_input", "").lower()
    plan: dict = {
        "intent_label": "chat",
        "plan_steps": [],
        "stop_tools": False,
        "worker_id": None,
        "tool_id": None,
        "confidence": 1.0,
    }

    doc = load_capabilities()
    tool_markers, skill_markers = get_plan_markers(doc)

    for marker, worker_id in skill_markers:
        if marker in text:
            plan["chosen_route"] = "delegate"
            plan["worker_id"] = worker_id
            plan["intent_label"] = "delegate"
            plan["plan_steps"] = [f"delegate to skill {worker_id}"]
            return {"plan": plan}

    for marker, tool_id in tool_markers:
        if marker in text:
            plan["chosen_route"] = "need_tools"
            plan["tool_id"] = tool_id
            plan["intent_label"] = "tool_use"
            plan["plan_steps"] = [f"react subgraph → {tool_id}"]
            return {"plan": plan}

    # legacy fallbacks
    for m in _BUILTIN_SKILL:
        if m.lower() in text:
            plan["chosen_route"] = "delegate"
            plan["worker_id"] = "echo_worker"
            plan["intent_label"] = "delegate"
            return {"plan": plan}
    for m in _BUILTIN_TOOL:
        if m.lower() in text:
            plan["chosen_route"] = "need_tools"
            plan["tool_id"] = "ping"
            plan["intent_label"] = "tool_use"
            return {"plan": plan}

    plan["chosen_route"] = "dialogue_only"
    plan["plan_steps"] = ["respond with dialogue only"]
    return {"plan": plan}