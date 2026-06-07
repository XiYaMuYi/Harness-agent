from __future__ import annotations

import os
from functools import lru_cache

DEFAULT_RERANK_MODEL = r"D:\AI_Project\models\bge-reranker-v2-m3"


@lru_cache(maxsize=1)
def _get_reranker(model_path: str):
    from sentence_transformers import CrossEncoder

    return CrossEncoder(model_path, device=os.getenv("HARNESS_RAG_DEVICE", "cpu"))


def rerank_pairs(query: str, passages: list[str], model_path: str | None = None) -> list[float]:
    if not passages:
        return []
    path = model_path or os.getenv("HARNESS_RERANK_MODEL", DEFAULT_RERANK_MODEL)
    model = _get_reranker(path)
    pairs = [[query, p[:2000]] for p in passages]
    scores = model.predict(pairs, show_progress_bar=False)
    return [float(s) for s in scores]