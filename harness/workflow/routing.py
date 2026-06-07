from __future__ import annotations

import os

from harness.state.schema import HarnessState

RAG_TOOL_IDS = frozenset({"obsidian_search", "obsidian_catalog", "obsidian_read_document"})


def use_rag_subgraph() -> bool:
    return os.getenv("HARNESS_RAG_USE_SUBGRAPH", "true").lower() in ("1", "true", "yes")


def should_use_rag_agent(state: HarnessState) -> bool:
    if not use_rag_subgraph():
        return False
    plan = state.get("plan") or {}
    if plan.get("chosen_route") != "need_tools":
        return False
    tool_id = plan.get("tool_id") or ""
    return tool_id in RAG_TOOL_IDS