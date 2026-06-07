from __future__ import annotations

import json
import os
import re

from harness.state.schema import HarnessState
from harness.workflow.context import WorkflowDeps
from harness.workflow.plan_schema import PlanResult, plan_result_to_state_slice
from harness.workflow.planning.catalog import build_skill_catalog_text, build_tool_catalog_text
from harness.workflow.planning.rule_plan import rule_plan

PLAN_SYSTEM = """你是 Harness 主管 Agent 的 **规划器（Plan）**。只输出 JSON，不要 markdown 代码块外的文字。

根据用户消息与会话记忆，从注册表中选择：
- route=dialogue_only：纯对话，不调用工具/子 Agent
- route=need_tools：调用一个 tool_id（参数写入 tool_args）
- route=delegate：交给 worker_id（Skill 子图，如未来的 OpenClaw/Hermes）

规则：
1. 用户要查笔记/知识库/vault/简历/搜索资料 → need_tools + obsidian_search，tool_args.query 用用户意图关键词（可含「简历」等）
2. 用户要查数据库/SQL/表 → need_tools + mysql_query，tool_args.sql 只能是 SELECT
3. 用户明确 /worker 或委派给某 skill → delegate + 对应 worker_id
4. 闲聊、澄清、与工具无关 → dialogue_only
5. tool_id/worker_id 必须为目录中存在的 id，否则 dialogue_only
6. multi_step 仅当需要多轮工具时才 true；单步检索为 false

输出 JSON schema：
{"route":"dialogue_only|need_tools|delegate","tool_id":null或字符串,"tool_args":{},"worker_id":null或字符串,"multi_step":false,"rationale":"简短中文","confidence":0.0-1.0,"intent_label":"chat|tool_use|delegate"}
"""


async def llm_plan(state: HarnessState, deps: WorkflowDeps) -> dict:
    perception = state.get("perception") or {}
    memory = state.get("memory_refs") or {}
    user = perception.get("normalized_input", "")
    history = memory.get("summary_snapshot", "(无)")

    catalog = build_tool_catalog_text(deps.tools) + "\n\n" + build_skill_catalog_text(deps.skills)
    user_prompt = f"""{catalog}

## 会话记忆
{history[:3000]}

## 用户消息
{user}

只输出一行 JSON。"""

    raw = await deps.llm.complete(PLAN_SYSTEM, user_prompt)
    result = _parse_plan_json(raw, deps)
    if result is None:
        return rule_plan(state)
    _clamp_to_registry(result, deps)
    return {"plan": plan_result_to_state_slice(result)}


def _parse_plan_json(raw: str, deps: WorkflowDeps) -> PlanResult | None:
    text = raw.strip()
    m = re.search(r"\{[\s\S]*\}", text)
    if m:
        text = m.group(0)
    try:
        data = json.loads(text)
        return PlanResult.model_validate(data)
    except Exception:
        return None


def _clamp_to_registry(result: PlanResult, deps: WorkflowDeps) -> None:
    if result.route == "need_tools":
        if not result.tool_id or not deps.tools.has(result.tool_id):
            result.route = "dialogue_only"
            result.tool_id = None
            result.tool_args = {}
            result.rationale = (result.rationale or "") + " [clamped: invalid tool_id]"
    if result.route == "delegate":
        if not result.worker_id or deps.skills.get(result.worker_id) is None:
            result.route = "dialogue_only"
            result.worker_id = None
            result.rationale = (result.rationale or "") + " [clamped: invalid worker_id]"


async def run_plan(state: HarnessState, deps: WorkflowDeps) -> dict:
    mode = os.getenv("HARNESS_PLAN_MODE", "llm").lower()
    if mode == "rule":
        return rule_plan(state)
    if mode == "hybrid":
        try:
            out = await llm_plan(state, deps)
            route = (out.get("plan") or {}).get("chosen_route")
            if route and route != "dialogue_only":
                return out
            # hybrid: if llm says dialogue, still try rule for tool markers
            rule_out = rule_plan(state)
            if (rule_out.get("plan") or {}).get("chosen_route") != "dialogue_only":
                return rule_out
            return out
        except Exception:
            return rule_plan(state)
    try:
        return await llm_plan(state, deps)
    except Exception:
        return rule_plan(state)