from __future__ import annotations

import json
from typing import Any


def format_session_memory(messages: list) -> str:
    lines = ["=== Session 持久化（Memory 层，跨多轮 turn）==="]
    if not messages:
        lines.append("(空 — 尚未 MemoryWrite)")
        return "\n".join(lines)
    for i, m in enumerate(messages):
        role = getattr(m, "role", m.get("role") if isinstance(m, dict) else "?")
        content = getattr(m, "content", m.get("content") if isinstance(m, dict) else str(m))
        lines.append(f"  [{i}] {role}: {content[:500]}{'…' if len(str(content)) > 500 else ''}")
    lines.append(f"共 {len(messages)} 条 → 下一轮 MemoryRecall 会拼进 summary_snapshot")
    return "\n".join(lines)


def format_state_snapshot(state: dict[str, Any], *, full: bool = False) -> str:
    lines = ["=== 本轮结束时的 HarnessState（图内 state，非 Smith 默认展示）==="]
    keys = (
        ["perception", "plan", "memory_refs", "output", "verify", "control", "act", "react"]
        if not full
        else list(state.keys())
    )
    for k in keys:
        if k not in state:
            continue
        val = state[k]
        lines.append(f"\n--- {k} ---")
        lines.append(json.dumps(val, ensure_ascii=False, indent=2))
    lines.append("\n说明: Session DB 存 user/assistant 原文；state 是单次 run 的权威结构，每轮 turn 从 initial_state 再起，recall 把 DB 注入 memory_refs。")
    return "\n".join(lines)