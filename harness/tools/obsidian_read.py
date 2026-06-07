from __future__ import annotations

import os
from typing import Any

from harness.rag.pg_store import load_full_document


async def read_document(action_input: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    """Read full note by vault-relative path (internal); user sees title in catalog."""
    vault_path = (config.get("vault_path") or os.getenv("HARNESS_OBSIDIAN_VAULT", "")).strip()
    doc_path = (action_input.get("doc_path") or action_input.get("path") or "").strip()
    if not vault_path or not doc_path:
        return {
            "observation": "obsidian_read_document: missing vault or doc_path",
            "final": True,
        }
    body = load_full_document(vault_path, doc_path)
    if not body:
        return {"observation": f"file not found: {doc_path}", "final": True}
    max_chars = int(action_input.get("max_chars", 20000))
    text = body[:max_chars]
    return {
        "mode": "full_doc",
        "doc_path": doc_path,
        "observation": f"[{doc_path}] (full document)\n{text}",
        "chunks": [{"path": doc_path, "text": text[:800]}],
        "chunk_count": 1,
        "final": True,
    }