from __future__ import annotations

import os
from typing import Any

async def search(action_input: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    """
    Obsidian vault hybrid RAG: heading-based chunks, FTS + pgvector + bge rerank.
    No domain-specific query hacks — use retrieval_mode in tool_args when needed.
    """
    query = (action_input.get("query") or action_input.get("message") or "").strip()
    top_k = int(action_input.get("top_k", 5))
    vault_path = (config.get("vault_path") or os.getenv("HARNESS_OBSIDIAN_VAULT", "")).strip()
    if not vault_path:
        return {
            "observation": "obsidian_search: HARNESS_OBSIDIAN_VAULT not configured",
            "chunks": [],
            "final": True,
        }

    tool_args = dict(action_input)
    mode = action_input.get("retrieval_mode") or action_input.get("mode")

    try:
        from harness.rag.pg_store import sync_vault
        from harness.rag.retrieval import hybrid_search

        if os.getenv("HARNESS_RAG_AUTO_INDEX", "false").lower() in ("1", "true", "yes"):
            sync_vault(vault_path, force=False)

        return hybrid_search(
            query or " ",
            vault_path=vault_path,
            top_k=top_k,
            retrieval_mode=mode,
            tool_args=tool_args,
        )
    except Exception as e:
        return {
            "observation": f"obsidian_search error: {e}",
            "chunks": [],
            "error": str(e),
            "final": True,
        }