from harness.state.schema import HarnessState
from harness.workflow.nodes.common import bump_step


async def memory_recall_node(state: HarnessState) -> dict:
    session_id = state["meta"]["session_id"]
    store = state["_session_store"]
    msgs = await store.get_messages(session_id, limit=30)
    snapshot = store.format_for_prompt(session_id, limit=20)
    keys = [f"msg:{i}" for i in range(len(msgs))]
    return {
        "memory_refs": {
            **state.get("memory_refs", {}),
            "recalled_keys": keys,
            "summary_snapshot": snapshot,
        },
        **bump_step(state),
    }


async def memory_write_node(state: HarnessState) -> dict:
    session_id = state["meta"]["session_id"]
    store = state["_session_store"]
    user_msg = state.get("perception", {}).get("last_user_message", "")
    assistant = state.get("output", {}).get("assistant_message", "")
    if user_msg:
        await store.append_message(session_id, "user", user_msg)
    if assistant:
        await store.append_message(session_id, "assistant", assistant)
    emitter = state.get("_emitter")
    if emitter:
        emitter.emit("harness.memory.write", {"session_id": session_id})
    return bump_step(state)