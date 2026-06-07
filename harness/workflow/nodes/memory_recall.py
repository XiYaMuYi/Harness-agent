from __future__ import annotations

from harness.state.schema import HarnessState
from harness.workflow.context import WorkflowDeps

async def memory_recall(state: HarnessState, deps: WorkflowDeps) -> dict:
    meta = state.get("meta") or {}
    session_id = meta.get("session_id", "")
    msgs = await deps.memory.get_messages(session_id, limit=30)
    lines: list[str] = []
    keys: list[str] = []
    for i, m in enumerate(msgs):
        keys.append(f"msg_{i}_{m.role}")
        lines.append(f"{m.role}: {m.content}")
    snapshot = "\n".join(lines) if lines else "(无历史)"
    deps.emitter.emit(
        "harness.memory.read",
        trace_id=(state.get("obs") or {}).get("trace_id", ""),
        run_id=meta.get("run_id"),
        session_id=session_id,
        count=len(msgs),
    )
    return {
        "memory_refs": {
            "recalled_keys": keys,
            "summary_snapshot": snapshot,
        }
    }