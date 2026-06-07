from __future__ import annotations

from harness.prompts.defaults import PROMPT_AFTER_TOOLS, PROMPT_DIALOGUE
from harness.prompts.loader import render_after_tools_prompt, render_dialogue_prompt
from harness.state.schema import HarnessState
from harness.workflow.context import WorkflowDeps


def _tool_result_text(state: HarnessState) -> str:
    react = state.get("react") or {}
    act = state.get("act") or {}
    if react.get("observation"):
        return str(react["observation"])
    calls = act.get("tool_calls") or []
    if calls:
        last = calls[-1]
        if last.get("error"):
            return f"error: {last['error']}"
        return str(last.get("output", ""))
    return ""


async def respond(state: HarnessState, deps: WorkflowDeps) -> dict:
    perception = state.get("perception") or {}
    memory = state.get("memory_refs") or {}
    plan = state.get("plan") or {}
    user = perception.get("normalized_input", "")
    history = memory.get("summary_snapshot", "")

    route = plan.get("chosen_route", "dialogue_only")
    tool_result = _tool_result_text(state)
    prompt_logical = PROMPT_DIALOGUE
    if route == "need_tools" and tool_result:
        system = render_after_tools_prompt(
            history=history,
            user_message=user,
            tool_result=tool_result,
        )
        prompt_logical = PROMPT_AFTER_TOOLS
    else:
        system = render_dialogue_prompt(history=history, user_message=user)

    from harness.observability.smith_spans import run_llm_trace

    text = await run_llm_trace(
        deps.llm,
        system,
        user,
        prompt_name=prompt_logical,
    )
    return {
        "output": {
            "assistant_message": text,
            "structured_payload": {"prompt_name": prompt_logical},
        },
    }