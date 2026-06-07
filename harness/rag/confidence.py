from __future__ import annotations

import os
from typing import Any

RERANK_MIN = float(os.getenv("HARNESS_RAG_RERANK_MIN", "0.12"))
RERANK_GAP = float(os.getenv("HARNESS_RAG_RERANK_GAP", "0.03"))


def assess_retrieval_confidence(
    chunks: list[dict[str, Any]],
    *,
    rerank_min: float | None = None,
    gap_min: float | None = None,
) -> dict[str, Any]:
    """
    Generic confidence from rerank scores (not calibrated probability).
    Returns needs_clarification, top_score, gap, reason.
    """
    rmin = rerank_min if rerank_min is not None else RERANK_MIN
    gmin = gap_min if gap_min is not None else RERANK_GAP
    if not chunks:
        return {
            "needs_clarification": True,
            "top_score": 0.0,
            "gap": 0.0,
            "reason": "no_chunks",
        }
    scores = [float(c.get("score", 0) or 0) for c in chunks]
    scores.sort(reverse=True)
    top = scores[0]
    second = scores[1] if len(scores) > 1 else 0.0
    gap = top - second
    reasons: list[str] = []
    if top < rmin:
        reasons.append(f"top_score_below_{rmin}")
    if len(scores) > 1 and gap < gmin:
        reasons.append(f"ambiguous_gap_{gmin}")
    needs = bool(reasons)
    return {
        "needs_clarification": needs,
        "top_score": round(top, 4),
        "gap": round(gap, 4),
        "reason": "+".join(reasons) if reasons else "ok",
    }