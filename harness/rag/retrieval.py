from __future__ import annotations

import os
from typing import Any

from harness.rag.embeddings import embed_query
from harness.rag.pg_store import EMBED_DIM, connect, ensure_schema, load_full_document
from harness.rag.rerank import rerank_pairs

RRF_K = 60
DENSE_TOP = int(os.getenv("HARNESS_RAG_DENSE_TOP", "40"))
SPARSE_TOP = int(os.getenv("HARNESS_RAG_SPARSE_TOP", "40"))
RERANK_TOP = int(os.getenv("HARNESS_RAG_RERANK_TOP", "8"))
FINAL_TOP = int(os.getenv("HARNESS_RAG_FINAL_TOP", "5"))
MAX_CHUNKS_PER_DOC = int(os.getenv("HARNESS_RAG_MAX_CHUNKS_PER_DOC", "1"))
MAX_DISTINCT_DOCS = int(os.getenv("HARNESS_RAG_MAX_DISTINCT_DOCS", "3"))


def _rrf_merge(rank_lists: list[list[str]]) -> dict[str, float]:
    scores: dict[str, float] = {}
    for ranks in rank_lists:
        for i, cid in enumerate(ranks):
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (RRF_K + i + 1)
    return scores


def _dense_search(
    conn, qvec: list[float], limit: int, doc_path_filter: str | None = None
) -> list[tuple[str, float]]:
    with conn.cursor() as cur:
        if doc_path_filter:
            cur.execute(
                """
                SELECT chunk_id, 1 - (embedding <=> %s::vector) AS score
                FROM rag_chunks
                WHERE embedding IS NOT NULL AND doc_path = %s
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (qvec, doc_path_filter, qvec, limit),
            )
        else:
            cur.execute(
                """
                SELECT chunk_id, 1 - (embedding <=> %s::vector) AS score
                FROM rag_chunks
                WHERE embedding IS NOT NULL
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (qvec, qvec, limit),
            )
        return [(r[0], float(r[1])) for r in cur.fetchall()]


def _sparse_search(
    conn, query: str, limit: int, doc_path_filter: str | None = None
) -> list[tuple[str, float]]:
    # simple config: whitespace tokenization; works for mixed zh/en in body
    q = query.strip()
    if not q:
        return []
    with conn.cursor() as cur:
        if doc_path_filter:
            cur.execute(
                """
                SELECT chunk_id, ts_rank_cd(tsv, plainto_tsquery('simple', %s)) AS rank
                FROM rag_chunks
                WHERE doc_path = %s AND tsv @@ plainto_tsquery('simple', %s)
                ORDER BY rank DESC
                LIMIT %s
                """,
                (q, doc_path_filter, q, limit),
            )
        else:
            cur.execute(
                """
                SELECT chunk_id, ts_rank_cd(tsv, plainto_tsquery('simple', %s)) AS rank
                FROM rag_chunks
                WHERE tsv @@ plainto_tsquery('simple', %s)
                ORDER BY rank DESC
                LIMIT %s
                """,
                (q, q, limit),
            )
        rows = cur.fetchall()
    return [(r[0], float(r[1])) for r in rows if r[1] and float(r[1]) > 0]


def _fetch_chunks(conn, chunk_ids: list[str]) -> dict[str, dict[str, Any]]:
    if not chunk_ids:
        return {}
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT chunk_id, doc_path, doc_title, heading_path, level, body, doc_role
            FROM rag_chunks WHERE chunk_id = ANY(%s)
            """,
            (chunk_ids,),
        )
        out = {}
        for row in cur.fetchall():
            out[row[0]] = {
                "chunk_id": row[0],
                "path": row[1],
                "doc_title": row[2],
                "heading_path": row[3],
                "level": row[4],
                "text": row[5],
                "doc_role": row[6],
            }
        return out


def _attach_score(hit: dict[str, Any], score: float) -> dict[str, Any]:
    out = dict(hit)
    out["score"] = round(float(score), 4)
    return out


def _diversify_reranked_hits(
    scored: list[tuple[str, float]],
    meta: dict[str, dict[str, Any]],
    *,
    max_per_doc: int = MAX_CHUNKS_PER_DOC,
    max_docs: int = MAX_DISTINCT_DOCS,
    final_top: int = FINAL_TOP,
) -> list[tuple[dict[str, Any], float]]:
    """Keep best rerank score per doc; cap chunks per doc and distinct doc count."""
    picked: list[tuple[dict[str, Any], float]] = []
    per_doc: dict[str, int] = {}
    distinct_docs = 0
    for cid, sc in scored:
        if cid not in meta:
            continue
        path = meta[cid]["path"]
        if per_doc.get(path, 0) >= max_per_doc:
            continue
        if per_doc.get(path, 0) == 0:
            if distinct_docs >= max_docs:
                continue
            distinct_docs += 1
        per_doc[path] = per_doc.get(path, 0) + 1
        picked.append((_attach_score(meta[cid], sc), sc))
        if len(picked) >= final_top:
            break
    return picked


def _format_citation(hit: dict[str, Any], index: int) -> str:
    path = hit.get("path", "")
    heading = hit.get("heading_path", "")
    cid = hit.get("chunk_id", "")
    return f"[{index}] `{path}` — {heading}" + (f" (chunk_id={cid})" if cid else "")


def _build_observation_and_chunks(
    picked: list[tuple[dict[str, Any], float]],
) -> tuple[str, list[dict[str, Any]], list[str]]:
    out_chunks: list[dict[str, Any]] = []
    citations: list[str] = []
    obs_parts: list[str] = []
    for i, (h, sc) in enumerate(picked, start=1):
        cite = _format_citation(h, i)
        citations.append(cite)
        out_chunks.append(
            {
                "citation_index": i,
                "chunk_id": h.get("chunk_id"),
                "path": h["path"],
                "heading_path": h["heading_path"],
                "score": h.get("score", sc),
                "text": h["text"][:1200],
            }
        )
        obs_parts.append(
            f"【引用 {i}】{cite}\nscore≈{sc:.3f}\n{h['text'][:1500]}"
        )
    observation = "\n\n---\n\n".join(obs_parts) if obs_parts else "(no matches)"
    if citations:
        observation = (
            "以下 chunk 供作答；回复中须用 [1][2]… 标注引用了哪几条。\n\n" + observation
        )
    return observation, out_chunks, citations


def infer_retrieval_mode(query: str, tool_args: dict[str, Any]) -> str:
    mode = (tool_args.get("retrieval_mode") or tool_args.get("mode") or "").strip().lower()
    if mode in ("full_doc", "document", "full"):
        return "full_doc"
    if mode in ("sections", "section", "hybrid"):
        return "sections"
    if mode in ("navigate", "nav"):
        return "navigate"
    # Generic phrasing only — no domain-specific keywords
    q = query.lower()
    full_markers = (
        "全文",
        "整篇",
        "整个文档",
        "完整文档",
        "full text",
        "entire document",
        "whole file",
        "read the file",
    )
    if any(m in query or m in q for m in full_markers):
        return "full_doc"
    nav_markers = ("在哪", "哪个文件", "哪篇笔记", "知识地图", "目录", "where is", "which note")
    if any(m in query for m in nav_markers):
        return "navigate"
    return "sections"


def hybrid_search(
    query: str,
    *,
    vault_path: str,
    top_k: int = 5,
    retrieval_mode: str | None = None,
    tool_args: dict[str, Any] | None = None,
    doc_path_filter: str | None = None,
) -> dict[str, Any]:
    tool_args = tool_args or {}
    doc_path_filter = doc_path_filter or tool_args.get("doc_path_filter") or tool_args.get("doc_path")
    mode = retrieval_mode or infer_retrieval_mode(query, tool_args)
    conn = connect()
    ensure_schema(conn)

    qvec = embed_query(query).tolist()
    dense = _dense_search(conn, qvec, DENSE_TOP, doc_path_filter)
    sparse = _sparse_search(conn, query, SPARSE_TOP, doc_path_filter)

    dense_ids = [c for c, _ in dense]
    sparse_ids = [c for c, _ in sparse]
    rrf = _rrf_merge([dense_ids, sparse_ids])
    if not rrf:
        conn.close()
        return {
            "mode": mode,
            "observation": f"(no matches) query={query!r}",
            "chunks": [],
            "chunk_count": 0,
            "final": True,
        }

    sorted_ids = sorted(rrf.keys(), key=lambda x: -rrf[x])[: max(RERANK_TOP * 3, 24)]
    meta = _fetch_chunks(conn, sorted_ids)
    passages = [
        f"{meta[cid]['doc_title']} | {meta[cid]['heading_path']}\n{meta[cid]['text']}"
        for cid in sorted_ids
        if cid in meta
    ]
    rerank_scores = rerank_pairs(query, passages)
    scored = list(zip(sorted_ids, rerank_scores))
    scored.sort(key=lambda x: -x[1])
    picked = _diversify_reranked_hits(
        scored,
        meta,
        max_per_doc=MAX_CHUNKS_PER_DOC,
        max_docs=MAX_DISTINCT_DOCS,
        final_top=max(top_k, FINAL_TOP),
    )

    if mode == "full_doc" and picked:
        best_hit, best_sc = picked[0]
        best_doc = best_hit["path"]
        full = load_full_document(vault_path, best_doc)
        if full:
            conn.close()
            cite = _format_citation(best_hit, 1)
            obs = (
                "以下 chunk 供作答；回复中须用 [1] 标注引用。\n\n"
                f"【引用 1】{cite} (full document)\n{full[:16000]}"
            )
            return {
                "mode": "full_doc",
                "observation": obs,
                "citations": [cite],
                "chunks": [
                    {
                        "citation_index": 1,
                        "chunk_id": best_hit.get("chunk_id"),
                        "path": best_doc,
                        "heading_path": best_hit.get("heading_path"),
                        "score": round(float(best_sc), 4),
                        "text": full[:800],
                    }
                ],
                "chunk_count": 1,
                "doc_path": best_doc,
                "final": True,
            }

    if mode == "navigate":
        nav_picked = picked[:FINAL_TOP]
        conn.close()
        citations = [_format_citation(h, i) for i, (h, _) in enumerate(nav_picked, start=1)]
        nav_lines = [
            f"[{i}] {h['path']} — {h['doc_title']} / {h['heading_path']}"
            for i, (h, _) in enumerate(nav_picked, start=1)
        ]
        obs = "Related notes (cite as [1][2]…):\n" + "\n".join(nav_lines)
        return {
            "mode": "navigate",
            "observation": obs,
            "citations": citations,
            "chunks": [
                {
                    "citation_index": i,
                    "chunk_id": h.get("chunk_id"),
                    "path": h["path"],
                    "score": round(float(sc), 4),
                    "text": h["heading_path"],
                }
                for i, (h, sc) in enumerate(nav_picked, start=1)
            ],
            "chunk_count": len(nav_lines),
            "final": True,
        }

    conn.close()
    observation, out_chunks, citations = _build_observation_and_chunks(picked)
    return {
        "mode": "sections",
        "observation": observation,
        "citations": citations,
        "chunks": out_chunks,
        "chunk_count": len(out_chunks),
        "query_used": query,
        "final": True,
    }