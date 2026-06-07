from __future__ import annotations

import json
import re
from typing import Any

from harness.llm.gateway import LLMGateway

REWRITE_SYSTEM = """你是检索查询改写助手。根据用户原意与候选笔记列表，输出 1～3 条更利于在笔记中检索的短查询。
规则：
- 只输出 JSON 数组，元素为字符串，不要 markdown 代码块。
- 每条查询 4～30 字，可含笔记标题中的关键词，不要编造笔记里没有的概念。
- 若已选定 doc_path，查询应聚焦该文档主题。"""


async def rewrite_queries_for_rag(
    llm: LLMGateway,
    *,
    user_message: str,
    catalog_candidates: list[dict[str, Any]],
    doc_path_filter: str | None = None,
    max_queries: int = 3,
) -> list[str]:
    lines = []
    for i, c in enumerate(catalog_candidates[:6], start=1):
        lines.append(
            f"[{i}] title={c.get('title')} folder={c.get('folder')} path={c.get('path')}"
        )
    catalog_text = "\n".join(lines) if lines else "(无候选)"
    user = (
        f"用户原话：{user_message}\n"
        f"已选文档 path（可为空）：{doc_path_filter or ''}\n"
        f"候选笔记：\n{catalog_text}\n"
        f"请输出最多 {max_queries} 条检索 query 的 JSON 数组。"
    )
    try:
        raw = await llm.complete(REWRITE_SYSTEM, user)
    except Exception:
        return [user_message.strip()] if user_message.strip() else []

    raw = raw.strip()
    m = re.search(r"\[[\s\S]*\]", raw)
    if m:
        raw = m.group(0)
    try:
        arr = json.loads(raw)
        if isinstance(arr, list):
            out = [str(x).strip() for x in arr if str(x).strip()][:max_queries]
            if out:
                return out
    except json.JSONDecodeError:
        pass
    return [user_message.strip()] if user_message.strip() else []


def pick_best_rewrite(queries: list[str], user_message: str) -> str:
    """Prefer longest substantive query; fallback first."""
    if not queries:
        return user_message
    scored = sorted(queries, key=lambda q: (-len(q), q))
    return scored[0]