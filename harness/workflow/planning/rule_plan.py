from __future__ import annotations

from harness.capabilities.loader import load_capabilities
from harness.capabilities.registrar import get_plan_markers
from harness.state.schema import HarnessState
from harness.workflow.plan_schema import PlanResult, plan_result_to_state_slice


def rule_plan(state: HarnessState) -> dict:
    """Keyword fallback when LLM plan fails or HARNESS_PLAN_MODE=rule."""
    text = (state.get("perception") or {}).get("normalized_input", "").lower()
    doc = load_capabilities()
    tool_markers, skill_markers = get_plan_markers(doc)

    for marker, worker_id in skill_markers:
        if marker in text:
            result = PlanResult(
                route="delegate",
                worker_id=worker_id,
                rationale=f"rule: matched skill marker {marker!r}",
                intent_label="delegate",
                confidence=0.6,
            )
            return {"plan": plan_result_to_state_slice(result)}

    for marker, tool_id in tool_markers:
        if marker in text:
            args: dict = {}
            if tool_id == "obsidian_search":
                args = {"query": (state.get("perception") or {}).get("normalized_input", ""), "top_k": 5}
            elif tool_id == "mysql_query":
                args = {"sql": ""}
            else:
                args = {"message": text}
            result = PlanResult(
                route="need_tools",
                tool_id=tool_id,
                tool_args=args,
                multi_step=False,
                rationale=f"rule: matched tool marker {marker!r}",
                intent_label="tool_use",
                confidence=0.6,
            )
            return {"plan": plan_result_to_state_slice(result)}

    result = PlanResult(
        route="dialogue_only",
        rationale="rule: no tool/skill marker matched",
        intent_label="chat",
        confidence=0.5,
    )
    return {"plan": plan_result_to_state_slice(result)}