from __future__ import annotations

import os
from typing import Any

from harness.rag.catalog import catalog_search


async def catalog(action_input: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    query = (action_input.get("query") or action_input.get("message") or "").strip()
    vault_path = (config.get("vault_path") or os.getenv("HARNESS_OBSIDIAN_VAULT", "")).strip()
    top_k = int(action_input.get("top_k", 8))
    if not vault_path:
        return {"observation": "obsidian_catalog: vault not configured", "final": True}
    return catalog_search(query, vault_path=vault_path, top_k=top_k)