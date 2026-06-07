from __future__ import annotations

import os
import re
from typing import Any


def doc_intent_boost_enabled() -> bool:
    """
    When false (default): doc_intent is metadata only; catalog/hybrid sort unchanged.
    When true: boost/penalize catalog + optional path SQL + full_doc shortcut for personal_resume.
  """
    return os.getenv("HARNESS_RAG_DOC_INTENT_BOOST", "false").lower() in ("1", "true", "yes")

# 用户可在 .env 用逗号路径片段覆盖/追加「真·个人履历」
_EXTRA_RESUME_PATHS = [
    p.strip()
    for p in os.getenv("HARNESS_RAG_RESUME_PATH_HINTS", "").split(",")
    if p.strip()
]

# 个人履历：路径/文件名信号（非 query 特判）
_RESUME_PATH_RE = re.compile(
    r"(简历文档|个人简历|个人履历|履历表|"
    r"resume|curriculum.?vitae|\bcv\b|"
    r"08_interview|interview.experience)",
    re.I,
)
_RESUME_TITLE_RE = re.compile(
    r"(简历文档|个人简历|面向.*工程师|教育经历|工作经历)",
    re.I,
)

# 项目包装/面试话术：应降权
_PACKAGING_PATH_RE = re.compile(
    r"(ChatBI|留学咨询|项目实战|面试硬稿|高级包装|项目话术|"
    r"面试高频|包装稿|简历描述|简历一页|简历项目)",
    re.I,
)
_PACKAGING_BODY_RE = re.compile(
    r"(简历描述建议|面试中怎么包装|贴到简历里|一页版|项目简介.*ChatBI|"
    r"工业化落地|知识助手.*面试)",
    re.I,
)

# 文件名仅「简历.md」且在 Systems 下 → 高概率是项目简历模块
_AMBIGUOUS_RESUME_NAME = re.compile(r"(^|/)简历\.md$", re.I)


def classify_document(doc_path: str, doc_title: str | None, preview: str) -> str:
    """
    Returns doc_intent:
      personal_resume | project_packaging | ambiguous_resume_name | general
    """
    path = doc_path.replace("\\", "/")
    title = (doc_title or "").strip()
    prev = (preview or "")[:500]

    for hint in _EXTRA_RESUME_PATHS:
        if hint.lower() in path.lower():
            return "personal_resume"

    if _PACKAGING_PATH_RE.search(path) or _PACKAGING_BODY_RE.search(prev):
        if not _RESUME_PATH_RE.search(path) and "简历文档" not in path:
            return "project_packaging"

    if _RESUME_PATH_RE.search(path) or _RESUME_TITLE_RE.search(title):
        if _PACKAGING_PATH_RE.search(path) and "简历文档" not in path:
            return "project_packaging"
        return "personal_resume"

    if _AMBIGUOUS_RESUME_NAME.search(path):
        return "ambiguous_resume_name"

    if _PACKAGING_BODY_RE.search(title):
        return "project_packaging"

    return "general"


def query_wants_personal_resume(query: str) -> bool:
    """Generic intent: user asks for CV with education/work history, not project blurb."""
    q = query.strip()
    if not q:
        return False
    markers = (
        "个人简历",
        "个人履历",
        "完整简历",
        "教育经历",
        "工作经历",
        "教育/工作",
        "真实履历",
        "我的简历",
        "personal resume",
        "full resume",
        "cv",
    )
    if any(m.lower() in q.lower() for m in markers):
        return True
    if "简历" in q and any(x in q for x in ("完整", "教育", "工作", "履历", "个人")):
        return True
    return False


def score_catalog_candidate(c: dict[str, Any], *, personal_resume_mode: bool) -> float:
    base = float(c.get("title_similarity", 0) or 0) * 0.55 + float(c.get("sparse_rank", 0) or 0) * 0.25
    intent = c.get("doc_intent") or classify_document(
        c.get("path", ""), c.get("title"), c.get("preview", "")
    )
    c["doc_intent"] = intent
    if personal_resume_mode:
        if intent == "personal_resume":
            base += 0.35
        elif intent == "project_packaging":
            base -= 0.45
        elif intent == "ambiguous_resume_name":
            base -= 0.25
    c["catalog_score"] = round(base, 4)
    return base


def rerank_catalog_candidates(
    candidates: list[dict[str, Any]], query: str
) -> list[dict[str, Any]]:
    pr = query_wants_personal_resume(query)
    for c in candidates:
        score_catalog_candidate(c, personal_resume_mode=pr)
    candidates.sort(key=lambda x: -(x.get("catalog_score", 0)))
    return candidates