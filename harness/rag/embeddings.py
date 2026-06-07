from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

import numpy as np

DEFAULT_EMBED_MODEL = r"D:\AI_Project\models\bge-small-zh-v1.5"


@lru_cache(maxsize=1)
def _get_model(model_path: str):
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(model_path, device=os.getenv("HARNESS_RAG_DEVICE", "cpu"))


def embed_texts(texts: list[str], model_path: str | None = None) -> np.ndarray:
    if not texts:
        return np.zeros((0, 512), dtype=np.float32)
    path = model_path or os.getenv("HARNESS_EMBED_MODEL", DEFAULT_EMBED_MODEL)
    model = _get_model(path)
    vecs = model.encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=False,
        batch_size=int(os.getenv("HARNESS_EMBED_BATCH", "32")),
    )
    return np.asarray(vecs, dtype=np.float32)


def embed_query(query: str, model_path: str | None = None) -> np.ndarray:
    return embed_texts([query], model_path=model_path)[0]