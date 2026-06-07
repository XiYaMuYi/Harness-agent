from __future__ import annotations

import os
from typing import Any

from harness.rag.catalog import catalog_search
from harness.rag.confidence import assess_retrieval_confidence
from harness.rag.progress import emit_rag_progress
from harness.rag.query_rewrite import pick_best_rewrite, rewrite_queries_for_rag
from harness.rag.retrieval import hybrid_search
from harness.rag.pg_store import load_full_document
from harness.state.schema import HarnessState
from harness.workflow.context import WorkflowDeps

MAX_ROUNDS = int(os.getenv("HARNESS_RAG_MAX_ROUNDS", "2"))


def _vault_path() -> str:
    return os.getenv("HARNESS_OBSIDIAN_VAULT", "").strip()


async def rag_catalog_node(state: HarnessState, deps: WorkflowDeps) -> dict:
    perception = state.get("perception") or {}
    plan = state.get("plan") or {}
    tool_args = dict(plan.get("tool_args") or {})
    query = tool_args.get("query") or perception.get("normalized_input", "")
    vault_path = _vault_path()
    rag = dict(state.get("rag") or {})
    rag["round"] = int(rag.get("round", 0)) + 1
    rag["max_rounds"] = MAX_ROUNDS
    msgs = list(rag.get("status_messages") or [])

    emit_rag_progress(
        deps,
        state,
        "catalog_start",
        "正在根据笔记标题与路径缩小范围（元数据检索）…",
        round=rag["round"],
    )
    cat = catalog_search(query, vault_path=vault_path, top_k=8)
    rag["catalog_candidates"] = cat.get("candidates") or []
    msg = f"找到 {cat.get('candidate_count', 0)} 篇可能相关的笔记。"
    msgs.append(msg)
    emit_rag_progress(deps, state, "catalog_done", msg, count=cat.get("candidate_count", 0))

    rag["status_messages"] = msgs
    return {
        "rag": rag,
        "react": {**(state.get("react") or {}), "observation": cat.get("observation", "")},
    }


async def rag_rewrite_node(state: HarnessState, deps: WorkflowDeps) -> dict:
    perception = state.get("perception") or {}
    plan = state.get("plan") or {}
    rag = dict(state.get("rag") or {})
    tool_args = dict(plan.get("tool_args") or {})
    user_msg = tool_args.get("query") or perception.get("normalized_input", "")
    msgs = list(rag.get("status_messages") or [])

    emit_rag_progress(deps, state, "rewrite_start", "正在根据候选笔记改写检索词（第 2 轮）…")
    queries = await rewrite_queries_for_rag(
        deps.llm,
        user_message=user_msg,
        catalog_candidates=rag.get("catalog_candidates") or [],
        doc_path_filter=rag.get("doc_path_filter"),
    )
    best = pick_best_rewrite(queries, user_msg)
    rag["rewritten_queries"] = queries
    rag["active_query"] = best
    rag["round"] = int(rag.get("round", 1)) + 1
    msgs.append(f"第 {rag['round']} 轮检索词：{best}")
    emit_rag_progress(deps, state, "rewrite_done", msgs[-1], queries=queries)
    return {"rag": {**rag, "status_messages": msgs}}


async def rag_retrieve_node(state: HarnessState, deps: WorkflowDeps) -> dict:
    perception = state.get("perception") or {}
    plan = state.get("plan") or {}
    rag = dict(state.get("rag") or {})
    tool_args = dict(plan.get("tool_args") or {})
    query = (
        rag.get("active_query")
        or tool_args.get("query")
        or perception.get("normalized_input", "")
    )
    doc_filter = rag.get("doc_path_filter")
    vault_path = _vault_path()
    msgs = list(rag.get("status_messages") or [])

    emit_rag_progress(
        deps,
        state,
        "retrieve_start",
        "正在混合检索正文片段（向量 + 关键词）…"
        + (f" 范围：{doc_filter}" if doc_filter else ""),
    )
    result = hybrid_search(
        query,
        vault_path=vault_path,
        top_k=int(tool_args.get("top_k", 5)),
        tool_args=tool_args,
        doc_path_filter=doc_filter,
    )
    chunks = result.get("chunks") or []
    conf = assess_retrieval_confidence(chunks)
    rag["confidence"] = conf
    rag["needs_clarification"] = conf.get("needs_clarification", False)
    msgs.append(
        f"检索完成，置信度 top={conf.get('top_score')} gap={conf.get('gap')}（{conf.get('reason')}）"
    )
    emit_rag_progress(
        deps,
        state,
        "retrieve_done",
        msgs[-1],
        **conf,
    )

    act = dict(state.get("act") or {})
    calls = list(act.get("tool_calls") or [])
    calls.append(
        {
            "tool_id": "obsidian_search",
            "input": {"query": query, "doc_path_filter": doc_filter},
            "output": result,
            "error": None,
        }
    )
    act["tool_calls"] = calls

    return {
        "rag": {**rag, "status_messages": msgs},
        "react": {
            **(state.get("react") or {}),
            "observation": result.get("observation", ""),
            "action": "obsidian_search",
        },
        "act": act,
        "output": dict(state.get("output") or {}),
    }


async def rag_decide_node(state: HarnessState, deps: WorkflowDeps) -> dict:
    """After catalog: pick doc filter for round 2 if clear winner; else mark clarify."""
    rag = dict(state.get("rag") or {})
    candidates = rag.get("catalog_candidates") or []
    msgs = list(rag.get("status_messages") or [])

    from harness.rag.doc_profiles import query_wants_personal_resume

    user_q = (state.get("perception") or {}).get("normalized_input", "")
    pr_mode = query_wants_personal_resume(user_q)

    if len(candidates) >= 1:
        top = candidates[0]
        second = candidates[1] if len(candidates) > 1 else None
        score_top = float(top.get("catalog_score", top.get("title_similarity", 0)) or 0)
        score_second = (
            float(second.get("catalog_score", second.get("title_similarity", 0)) or 0)
            if second
            else 0.0
        )
        gap = score_top - score_second
        intent = top.get("doc_intent", "general")

        if intent == "personal_resume" and pr_mode:
            rag["doc_path_filter"] = top["path"]
            plan_patch = dict(state.get("plan") or {})
            ta = dict(plan_patch.get("tool_args") or {})
            ta["retrieval_mode"] = "full_doc"
            plan_patch["tool_args"] = ta
            emit_rag_progress(
                deps,
                state,
                "focus_doc",
                f"识别为个人履历笔记，将读取全文：{top.get('title')}",
                doc_path=top["path"],
            )
            msgs.append(f"个人履历：{top['title']}")
            return {"rag": {**rag, "status_messages": msgs}, "plan": plan_patch}

        if score_top >= 0.35 and gap >= 0.04:
            rag["doc_path_filter"] = top["path"]
            emit_rag_progress(
                deps,
                state,
                "focus_doc",
                f"将检索范围聚焦到：{top.get('title')}（文件夹 {top.get('folder') or '根'}）",
                doc_path=top["path"],
            )
            msgs.append(f"聚焦文档：{top['title']}")
        else:
            rag["needs_clarification"] = True
            emit_rag_progress(
                deps,
                state,
                "ambiguous_catalog",
                "多篇笔记都可能相关，稍后会请你确认要哪一篇。",
            )
    return {"rag": {**rag, "status_messages": msgs}}


async def rag_finalize_node(state: HarnessState, deps: WorkflowDeps) -> dict:
    rag = dict(state.get("rag") or {})
    plan = dict(state.get("plan") or {})
    conf = rag.get("confidence") or {}
    output = dict(state.get("output") or {})
    react = dict(state.get("react") or {})
    candidates = rag.get("catalog_candidates") or []

    if rag.get("needs_clarification") or conf.get("needs_clarification"):
        lines = ["我在知识库里找到多篇可能相关的笔记，请回复编号或更具体说明你要哪一篇：", ""]
        for i, c in enumerate(candidates[:6], start=1):
            lines.append(f"  [{i}] {c.get('title')} — {c.get('folder') or 'vault'}")
        lines.append("")
        lines.append("（无需输入完整路径，回复编号即可。）")
        hint = "\n".join(lines)
        output["structured_payload"] = {
            **(output.get("structured_payload") or {}),
            "rag_clarification": True,
            "candidates": [
                {"index": i, "title": c.get("title"), "folder": c.get("folder")}
                for i, c in enumerate(candidates[:6], start=1)
            ],
        }
        react["observation"] = (react.get("observation") or "") + "\n\n---\n低置信度澄清提示：\n" + hint
        emit_rag_progress(deps, state, "clarify", "匹配置信度偏低，需要您确认目标笔记。")
    else:
        emit_rag_progress(deps, state, "done", "检索完成，正在整理回复。")
        doc_filter = rag.get("doc_path_filter")
        if doc_filter and not rag.get("needs_clarification"):
            from harness.rag.retrieval import infer_retrieval_mode

            perception = state.get("perception") or {}
            user_msg = (state.get("plan") or {}).get("tool_args", {}).get("query") or perception.get(
                "normalized_input", ""
            )
            mode = infer_retrieval_mode(user_msg, {})
            if mode == "full_doc" or (plan.get("tool_args") or {}).get("retrieval_mode") == "full_doc":
                vault = _vault_path()
                full = load_full_document(vault, doc_filter)
                if full:
                    react["observation"] = (
                        f"[{doc_filter}] (full document)\n{full[:16000]}"
                    )
                    rag["read_full_document"] = True
                    emit_rag_progress(deps, state, "read_full", f"已加载整篇：{doc_filter}")

    plan["stop_tools"] = True
    return {"rag": rag, "plan": plan, "react": react, "output": output}