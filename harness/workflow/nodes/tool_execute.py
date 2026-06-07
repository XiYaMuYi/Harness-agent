from __future__ import annotations

from harness.state.schema import HarnessState
from harness.workflow.context import WorkflowDeps

async def tool_execute_direct(state: HarnessState, deps: WorkflowDeps) -> dict:
    """Single-step tool from Plan (tool_id + tool_args); not Worker, not ReAct loop."""
    plan = state.get("plan") or {}
    tool_id = plan.get("tool_id") or "ping"
    action_input = dict(plan.get("tool_args") or {})
    if tool_id == "obsidian_search" and not action_input.get("query"):
        action_input["query"] = (state.get("perception") or {}).get("normalized_input", "")
    react = dict(state.get("react") or {})
    act = dict(state.get("act") or {})
    calls = list(act.get("tool_calls") or [])
    error = None
    output = None
    try:
        if not deps.tools.has(tool_id):
            raise KeyError(f"Unknown tool: {tool_id}")
        output = await deps.tools.invoke(tool_id, action_input)
        obs_str = str(output)
        if isinstance(output, dict) and "observation" in output:
            obs_str = str(output["observation"])
        react["observation"] = obs_str
        react["action"] = tool_id
        react["action_input"] = action_input
    except Exception as e:
        error = str(e)
        react["observation"] = f"error: {e}"
    calls.append({"tool_id": tool_id, "input": action_input, "output": output, "error": error})
    act["tool_calls"] = calls
    obs = state.get("obs") or {}
    deps.emitter.emit(
        "harness.tool.invoke",
        trace_id=obs.get("trace_id", ""),
        tool_id=tool_id,
        error=error,
        direct=True,
    )
    plan = dict(plan)
    plan["stop_tools"] = True
    return {"react": react, "act": act, "plan": plan}