from __future__ import annotations

import os
from typing import Any

from harness.rag.embeddings import embed_query
from harness.rag.pg_store import connect, ensure_schema

CATALOG_TOP = int(os.getenv("HARNESS_RAG_CATALOG_TOP", "8"))


def _title_from_path(doc_path: str, doc_title: str | None) -> str:
    if doc_title and doc_title.strip():
        return doc_title.strip()
    return doc_path.rsplit("/", 1)[-1].replace(".md", "")


def catalog_search(
    query: str,
    *,
    vault_path: str,
    top_k: int = CATALOG_TOP,
) -> dict[str, Any]:
    """
    Stage-1: document-level candidates (title, path, folder, short preview).
    No full hybrid chunk dump.
    """
    conn = connect()
    ensure_schema(conn)
    q = query.strip()
    candidates: list[dict[str, Any]] = []

    with conn.cursor() as cur:
        if q:
            cur.execute(
                """
                SELECT d.doc_path, d.doc_title, d.doc_role, left(d.body, 280) AS preview,
                       ts_rank_cd(
                         to_tsvector('simple', coalesce(d.doc_title,'') || ' ' || coalesce(d.doc_path,'')),
                         plainto_tsquery('simple', %s)
                       ) AS rank
                FROM rag_documents d
                WHERE to_tsvector('simple', coalesce(d.doc_title,'') || ' ' || coalesce(d.doc_path,''))
                      @@ plainto_tsquery('simple', %s)
                ORDER BY rank DESC NULLS LAST
                LIMIT %s
                """,
                (q, q, top_k),
            )
            rows = cur.fetchall()
            if not rows:
                cur.execute(
                    """
                    SELECT d.doc_path, d.doc_title, d.doc_role, left(d.body, 280) AS preview, 0.0::float AS rank
                    FROM rag_documents d
                    WHERE d.doc_path ILIKE %s OR d.doc_title ILIKE %s OR d.body ILIKE %s
                    ORDER BY length(d.body) ASC
                    LIMIT %s
                    """,
                    (f"%{q[:40]}%", f"%{q[:40]}%", f"%{q[:40]}%", top_k),
                )
                rows = cur.fetchall()
        else:
            cur.execute(
                """
                SELECT doc_path, doc_title, doc_role, left(body, 280), 0.0::float
                FROM rag_documents ORDER BY mtime DESC LIMIT %s
                """,
                (top_k,),
            )
            rows = cur.fetchall()

    for row in rows:
        path, title, role, preview, rank = row[0], row[1], row[2], row[3], float(row[4] or 0)
        folder = path.rsplit("/", 1)[0] if "/" in path else ""
        from harness.rag.doc_profiles import classify_document

        prev_s = (preview or "").strip()
        candidates.append(
            {
                "path": path,
                "title": _title_from_path(path, title),
                "folder": folder,
                "doc_role": role,
                "doc_intent": classify_document(path, title, prev_s),
                "preview": prev_s,
                "sparse_rank": rank,
            }
        )

    from harness.rag.doc_profiles import query_wants_personal_resume, rerank_catalog_candidates

    if q and query_wants_personal_resume(q):
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT d.doc_path, d.doc_title, d.doc_role, left(d.body, 280) AS preview, 0.5::float AS rank
                FROM rag_documents d
                WHERE d.doc_path ILIKE %s OR d.doc_path ILIKE %s OR d.doc_title ILIKE %s
                LIMIT %s
                """,
                ("%简历文档%", "%08_interview%", "%个人简历%", top_k),
            )
            seen = {c["path"] for c in candidates}
            for row in cur.fetchall():
                path, title, role, preview, rank = row[0], row[1], row[2], row[3], float(row[4])
                if path in seen:
                    continue
                seen.add(path)
                folder = path.rsplit("/", 1)[0] if "/" in path else ""
                from harness.rag.doc_profiles import classify_document

                prev_s = (preview or "").strip()
                candidates.append(
                    {
                        "path": path,
                        "title": _title_from_path(path, title),
                        "folder": folder,
                        "doc_role": role,
                        "doc_intent": classify_document(path, title, prev_s),
                        "preview": prev_s,
                        "sparse_rank": rank,
                    }
                )

    # Light dense: compare query to doc titles only (cheap)
    if q and candidates:
        try:
            titles = [f"{c['title']} {c['path']}" for c in candidates]
            from harness.rag.embeddings import embed_texts

            qv = embed_query(q)
            tv = embed_texts(titles)
            sims = (tv @ qv).tolist()
            for c, s in zip(candidates, sims):
                c["title_similarity"] = round(float(s), 4)
        except Exception:
            pass
    if candidates:
        rerank_catalog_candidates(candidates, q or "")

    conn.close()
    lines = []
    for i, c in enumerate(candidates[:top_k], start=1):
        lines.append(
            f"[{i}] {c['title']}（{c['folder'] or 'vault 根'}）\n    路径: {c['path']}\n    摘要: {c['preview'][:200]}…"
            if len(c.get("preview", "")) > 200
            else f"[{i}] {c['title']}（{c['folder'] or 'vault 根'}）\n    路径: {c['path']}\n    摘要: {c.get('preview', '')}"
        )
    observation = "候选笔记（元数据轮）：\n" + "\n".join(lines) if lines else "(无候选文档)"
    return {
        "mode": "catalog",
        "candidates": candidates[:top_k],
        "candidate_count": len(candidates[:top_k]),
        "observation": observation,
        "final": False,
    }