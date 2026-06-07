from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import psycopg2
from pgvector.psycopg2 import register_vector
from psycopg2.extras import execute_batch

from harness.rag.chunker import chunk_markdown_file, iter_vault_markdown
from harness.rag.embeddings import embed_texts

EMBED_DIM = 512  # bge-small-zh-v1.5


def _dsn() -> str:
    return os.getenv(
        "HARNESS_PG_DSN",
        "postgresql://postgres:postgres@127.0.0.1:5432/harness_rag",
    )


def connect():
    conn = psycopg2.connect(_dsn())
    register_vector(conn)
    return conn


def ensure_schema(conn) -> None:
    with conn.cursor() as cur:
        cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
        cur.execute(
            f"""
            CREATE TABLE IF NOT EXISTS rag_documents (
                doc_path TEXT PRIMARY KEY,
                doc_title TEXT,
                doc_role TEXT,
                mtime DOUBLE PRECISION,
                body TEXT
            )
            """
        )
        cur.execute(
            f"""
            CREATE TABLE IF NOT EXISTS rag_chunks (
                chunk_id TEXT PRIMARY KEY,
                doc_path TEXT REFERENCES rag_documents(doc_path) ON DELETE CASCADE,
                doc_title TEXT,
                heading_path TEXT,
                level INT,
                char_start INT,
                char_end INT,
                body TEXT,
                doc_role TEXT,
                embedding vector({EMBED_DIM}),
                tsv tsvector
            )
            """
        )
        cur.execute(
            "CREATE INDEX IF NOT EXISTS idx_rag_chunks_doc ON rag_chunks(doc_path)"
        )
        cur.execute(
            "CREATE INDEX IF NOT EXISTS idx_rag_chunks_tsv ON rag_chunks USING GIN(tsv)"
        )
    conn.commit()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_rag_chunks_embedding
                ON rag_chunks USING ivfflat (embedding vector_cosine_ops)
                WITH (lists = 100)
                """
            )
        conn.commit()
    except Exception:
        conn.rollback()


def _to_tsvector_text(title: str, heading: str, body: str) -> str:
    return f"{title}\n{heading}\n{body}"


def rebuild_document(conn, vault: Path, rel_path: str, body: str, mtime: float) -> int:
    chunks = chunk_markdown_file(rel_path, body)
    if not chunks:
        return 0
    texts = [
        _to_tsvector_text(c.doc_title, c.heading_path, c.body) for c in chunks
    ]
    vecs = embed_texts(texts)
    with conn.cursor() as cur:
        cur.execute("DELETE FROM rag_chunks WHERE doc_path = %s", (rel_path,))
        cur.execute("DELETE FROM rag_documents WHERE doc_path = %s", (rel_path,))
        cur.execute(
            """
            INSERT INTO rag_documents (doc_path, doc_title, doc_role, mtime, body)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (rel_path, chunks[0].doc_title, chunks[0].doc_role, mtime, body),
        )
        rows = []
        for c, vec in zip(chunks, vecs):
            tsv_src = _to_tsvector_text(c.doc_title, c.heading_path, c.body)
            rows.append(
                (
                    c.chunk_id,
                    c.doc_path,
                    c.doc_title,
                    c.heading_path,
                    c.level,
                    c.char_start,
                    c.char_end,
                    c.body,
                    c.doc_role,
                    vec.tolist(),
                    tsv_src,
                )
            )
        execute_batch(
            cur,
            f"""
            INSERT INTO rag_chunks (
                chunk_id, doc_path, doc_title, heading_path, level,
                char_start, char_end, body, doc_role, embedding, tsv
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::vector,
                to_tsvector('simple', %s)
            )
            """,
            rows,
            page_size=50,
        )
    conn.commit()
    return len(chunks)


def sync_vault(vault_path: str, force: bool = False) -> dict[str, Any]:
    vault = Path(vault_path)
    conn = connect()
    ensure_schema(conn)
    stats = {"indexed_docs": 0, "indexed_chunks": 0, "skipped": 0}
    for rel, body in iter_vault_markdown(vault):
        full = vault / rel
        mtime = full.stat().st_mtime
        with conn.cursor() as cur:
            cur.execute(
                "SELECT mtime FROM rag_documents WHERE doc_path = %s", (rel,)
            )
            row = cur.fetchone()
        if not force and row and abs(float(row[0]) - mtime) < 1e-6:
            stats["skipped"] += 1
            continue
        n = rebuild_document(conn, vault, rel, body, mtime)
        stats["indexed_docs"] += 1
        stats["indexed_chunks"] += n
    conn.close()
    return stats


def load_full_document(vault_path: str, doc_path: str) -> str | None:
    p = Path(vault_path) / doc_path
    if not p.is_file():
        return None
    return p.read_text(encoding="utf-8", errors="replace")