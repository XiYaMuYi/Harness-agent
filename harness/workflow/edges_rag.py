from __future__ import annotations

import os

from harness.state.schema import HarnessState

MAX_ROUNDS = int(os.getenv("HARNESS_RAG_MAX_ROUNDS", "2"))


def route_after_rag_retrieve(state: HarnessState) -> str:
    rag = state.get("rag") or {}
    round_n = int(rag.get("round", 1))
    max_r = int(rag.get("max_rounds", MAX_ROUNDS))
    conf = rag.get("confidence") or {}
    rmin = float(os.getenv("HARNESS_RAG_RERANK_MIN", "0.12"))
    if rag.get("needs_clarification") or conf.get("needs_clarification"):
        return "finalize"
    if round_n >= max_r:
        return "finalize"
    top = float(conf.get("top_score", 0) or 0)
    if conf.get("reason") == "ok" and top >= rmin:
        return "finalize"
    return "rewrite_retry"