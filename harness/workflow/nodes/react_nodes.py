from __future__ import annotations

from harness.state.schema import HarnessState
from harness.workflow.context import WorkflowDeps

async def react_thought(state: HarnessState, deps: WorkflowDeps) -> dict:
    control = dict(state.get("control") or {})
    react = dict(state.get("react") or {})
    turn = int(control.get("react_turn", 0)) + 1
    control["react_turn"] = turn
    text = (state.get("perception") or {}).get("normalized_input", "")
    plan = state.get("plan") or {}
    tool_id = plan.get("tool_id") or "ping"
    if not deps.tools.has(tool_id):
        tool_id = deps.tools.list_ids()[0] if deps.tools.list_ids() else "ping"
    react["thought"] = f"Invoke {tool_id} for: {text[:120]}"
    react["action"] = tool_id
    planned_args = dict(plan.get("tool_args") or {})
    if planned_args:
        react["action_input"] = planned_args
    elif tool_id == "obsidian_search":
        react["action_input"] = {"query": text, "top_k": 5}
    elif tool_id == "mysql_query":
        react["action_input"] = {"sql": text}
    else:
        react["action_input"] = {"message": text or "ping"}
    history = list(react.get("history") or [])
    history.append({"turn": turn, "thought": react["thought"]})
    react["history"] = history
    deps.emitter.emit(
        "harness.react.turn",
        trace_id=(state.get("obs") or {}).get("trace_id", ""),
        turn=turn,
        action=react["action"],
    )
    return {"control": control, "react": react}

async def react_action_select(state: HarnessState, deps: WorkflowDeps) -> dict:
    react = dict(state.get("react") or {})
    if not react.get("action"):
        react["action"] = "ping"
        react["action_input"] = {"message": "ping"}
    return {"react": react}

async def react_tool_execute(state: HarnessState, deps: WorkflowDeps) -> dict:
    react = dict(state.get("react") or {})
    act = dict(state.get("act") or {})
    tool_id = react.get("action", "ping")
    action_input = dict(react.get("action_input") or {})
    calls = list(act.get("tool_calls") or [])
    error = None
    output = None
    try:
        output = await deps.tools.invoke(tool_id, action_input)
        obs_str = str(output)
        if isinstance(output, dict) and "observation" in output:
            obs_str = str(output["observation"])
        react["observation"] = obs_str
    except Exception as e:
        error = str(e)
        react["observation"] = f"error: {e}"
    calls.append(
        {"tool_id": tool_id, "input": action_input, "output": output, "error": error}
    )
    act["tool_calls"] = calls
    deps.emitter.emit(
        "harness.tool.invoke",
        trace_id=(state.get("obs") or {}).get("trace_id", ""),
        tool_id=tool_id,
        error=error,
    )
    return {"react": react, "act": act}

async def react_observation(state: HarnessState, deps: WorkflowDeps) -> dict:
    """Only record observation; final user text is produced by respond (after_tools prompt)."""
    plan = dict(state.get("plan") or {})
    plan["stop_tools"] = True
    return {"plan": plan}