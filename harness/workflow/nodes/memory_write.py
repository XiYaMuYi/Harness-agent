from __future__ import annotations

from harness.state.schema import HarnessState
from harness.workflow.context import WorkflowDeps


async def memory_write(state: HarnessState, deps: WorkflowDeps) -> dict:
    meta = state.get("meta") or {}
    session_id = meta.get("session_id", "")
    perception = state.get("perception") or {}
    output = state.get("output") or {}
    user_msg = perception.get("last_user_message", "")
    assistant = output.get("assistant_message", "")
    verify = state.get("verify") or {}
    control = state.get("control") or {}
    if not assistant.strip() and not verify.get("check_passed"):
        assistant = "抱歉，本轮回复未通过自检，请换一种问法再试。"
        output = {**output, "assistant_message": assistant}
    if control.get("halt_reason") == "verify_failed" and not assistant.strip():
        assistant = "抱歉，本轮回复未通过自检，请换一种问法再试。"
    if user_msg:
        await deps.memory.append_message(session_id, "user", user_msg)
    if assistant:
        await deps.memory.append_message(session_id, "assistant", assistant)
    partial: dict = {}
    if assistant != (state.get("output") or {}).get("assistant_message"):
        partial["output"] = {"assistant_message": assistant}
    deps.emitter.emit(
        "harness.memory.write",
        trace_id=(state.get("obs") or {}).get("trace_id", ""),
        run_id=meta.get("run_id"),
        session_id=session_id,
        wrote_user=bool(user_msg),
        wrote_assistant=bool(assistant),
    )
    return partial