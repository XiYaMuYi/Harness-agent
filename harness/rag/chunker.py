from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)
_MAX_SECTION_CHARS = 4000
_PARA_OVERLAP_CHARS = 120


@dataclass
class SectionChunk:
    chunk_id: str
    doc_path: str
    doc_title: str
    heading_path: str
    level: int
    char_start: int
    char_end: int
    body: str
    doc_role: str


def _doc_title(body: str, fallback: str) -> str:
    m = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
    if m:
        return m.group(1).strip()
    return Path(fallback).stem


def _infer_doc_role(rel_path: str) -> str:
    p = rel_path.replace("\\", "/").lower()
    if "简历文档" in rel_path or "08_interview" in p or "/04-" in p and "简历" in rel_path:
        return "artifact"
    if "/01_moc/" in p or p.startswith("01_moc/"):
        return "moc"
    if "/02_lessons/" in p or p.startswith("02_lessons/"):
        return "lesson"
    if "/03_concepts/" in p or p.startswith("03_concepts/"):
        return "concept"
    return "note"


def _split_paragraphs(text: str, doc_path: str, heading_path: str, level: int, base_start: int) -> list[SectionChunk]:
    if len(text) <= _MAX_SECTION_CHARS:
        cid = hashlib.sha256(f"{doc_path}:{heading_path}:{base_start}".encode()).hexdigest()[:20]
        return [
            SectionChunk(
                chunk_id=cid,
                doc_path=doc_path,
                doc_title="",
                heading_path=heading_path,
                level=level,
                char_start=base_start,
                char_end=base_start + len(text),
                body=text.strip(),
                doc_role="",
            )
        ]
    parts = re.split(r"\n\n+", text)
    out: list[SectionChunk] = []
    buf: list[str] = []
    buf_len = 0
    pos = base_start
    for para in parts:
        plen = len(para) + 2
        if buf_len + plen > _MAX_SECTION_CHARS and buf:
            piece = "\n\n".join(buf)
            cid = hashlib.sha256(f"{doc_path}:{heading_path}:{pos}".encode()).hexdigest()[:20]
            out.append(
                SectionChunk(
                    chunk_id=cid,
                    doc_path=doc_path,
                    doc_title="",
                    heading_path=heading_path,
                    level=level,
                    char_start=pos,
                    char_end=pos + len(piece),
                    body=piece.strip(),
                    doc_role="",
                )
            )
            pos += len(piece)
            buf = [para]
            buf_len = plen
        else:
            buf.append(para)
            buf_len += plen
    if buf:
        piece = "\n\n".join(buf)
        cid = hashlib.sha256(f"{doc_path}:{heading_path}:{pos}".encode()).hexdigest()[:20]
        out.append(
            SectionChunk(
                chunk_id=cid,
                doc_path=doc_path,
                doc_title="",
                heading_path=heading_path,
                level=level,
                char_start=pos,
                char_end=pos + len(piece),
                body=piece.strip(),
                doc_role="",
            )
        )
    return out


def chunk_markdown_file(rel_path: str, body: str) -> list[SectionChunk]:
    doc_role = _infer_doc_role(rel_path)
    title = _doc_title(body, rel_path)
    if not body.strip():
        return []

    headings = list(_HEADING_RE.finditer(body))
    if not headings:
        chunks = _split_paragraphs(body, rel_path, title or rel_path, 1, 0)
        for c in chunks:
            c.doc_title = title
            c.doc_role = doc_role
        return chunks

    sections: list[tuple[int, int, int, str, str]] = []
    for i, m in enumerate(headings):
        level = len(m.group(1))
        htext = m.group(2).strip()
        start = m.start()
        end = headings[i + 1].start() if i + 1 < len(headings) else len(body)
        sections.append((start, end, level, htext, body[start:end]))

    path_stack: list[tuple[int, str]] = []
    all_chunks: list[SectionChunk] = []
    for start, end, level, htext, section_body in sections:
        while path_stack and path_stack[-1][0] >= level:
            path_stack.pop()
        path_stack.append((level, htext))
        heading_path = " > ".join(p[1] for p in path_stack)
        content_without_heading = _HEADING_RE.sub("", section_body, count=1).strip()
        if not content_without_heading:
            content_without_heading = htext
        sub = _split_paragraphs(content_without_heading, rel_path, heading_path, level, start)
        for c in sub:
            c.doc_title = title
            c.doc_role = doc_role
        all_chunks.extend(sub)

    if not all_chunks:
        chunks = _split_paragraphs(body, rel_path, title, 1, 0)
        for c in chunks:
            c.doc_title = title
            c.doc_role = doc_role
        return chunks
    return all_chunks


def iter_vault_markdown(vault: Path) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for md in vault.rglob("*.md"):
        if ".obsidian" in md.parts or ".harness_rag" in md.parts:
            continue
        try:
            text = md.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if len(text.strip()) < 2:
            continue
        rel = str(md.relative_to(vault)).replace("\\", "/")
        out.append((rel, text))
    return out