# 08 意图与 Plan：从规则关键词到结构化路由

## 1. 你的判断对不对？

**对。** 根因是 **Plan 层没有真正做「意图 → 选路/选工具」**，只靠 `plan_markers` 子串匹配时：

- 用户说法一变就漏（「搜简历」「开始搜索」等）
- 模型在 `dialogue_only` 下只能按秘书 prompt **口头追问**，看起来像「补槽位」，其实不是槽位引擎
- Smith 里看不到 `obsidian_search`，是因为 **根本没进 `need_tools`**

在 `capabilities.yaml` 里堆关键词是 **运维补丁**，不是意图层方案；可以保留作 **LLM 失败时的 fallback**，不应是唯一路由。

---

## 2. 和 Function Calling 的关系（别混两层）

| 阶段 | 职责 | 推荐实现 |
|------|------|----------|
| **Plan（路由）** | 要不要用能力？用 **tool** 还是 **worker** 还是 **纯对话**？ | **结构化输出**（PydanticAI / JSON schema），输入 = 用户句 + 会话摘要 + **工具目录摘要** |
| **Act（执行）** | 参数从哪来、怎么调 API | **确定性调用** `ToolRegistry.invoke(tool_id, args)`；参数由 **小模型结构化** 或 **规则+原文** 生成 |
| **ReAct 子图** | 多步 tool 循环、观察再决策 | 需要多步时再用；单步检索不必强行 ReAct |

你说的「solve 里用 function calling 转成准确调用」——更专业的拆法是：

- **Plan**：输出 `PlanResult { route, tool_id?, worker_id?, tool_args?, rationale }`（**不是**让主对话模型自由 chat）
- **Execute**：Runtime 根据 `tool_id` 调注册表；**FC 可选**：若用 OpenAI 兼容 `tools=`，应用 **注册表自动生成的 schema**，且 **tool_choice** 在 Plan 已定时可设为指定函数

**不建议**：让同一个大模型在 Respond 里同时聊天 + 随便 FC，会和「反幻觉 / 主管不编造」冲突。

架构文档已定调：**Plan / SelfCheck 用 PydanticAI**（见 `03_stack_composition.md`），**LangGraph 独占编排**。

---

## 3. 推荐流水线（根本方案）

```text
Perceive
  → MemoryRecall（原文 + summary_snapshot）
  → Plan（核心升级）
       输入:
         - last_user_message（原文，不强制先「扩写」）
         - memory_refs.summary_snapshot（最近 N 轮）
         - tool_catalog: 从 capabilities 动态生成
           [{ id, description, when_to_use, json_schema_summary }]
         - skill_catalog: 同上
       输出 (Pydantic PlanResult):
         - route: dialogue_only | need_tools | delegate
         - tool_id: str | null   # 必须在 catalog 内
         - worker_id: str | null
         - tool_args: dict | null  # 如 { "query": "..." }
         - confidence: float
         - rationale: str（短，可进 Smith metadata）
       失败/超时:
         → fallback rule_plan（关键词，弱）
  → Route（纯函数，不变）
  → need_tools:
       优先「单步工具」: ToolExecute(plan.tool_id, plan.tool_args)
       仅当 plan 标记 multi_step 或 tool 返回 continue 时再进 ReAct 子图
  → Respond（仅汇总 tool/worker 结果或纯对话）
  → SelfCheck → MemoryWrite
```

### 要不要「用户原文扩写增强」？

| 做法 | 建议 |
|------|------|
| 单独扩写节点 | **非必须**；多一次 LLM、多漂移。可把「指代消解/补全」写进 **Plan 的 system**，用 **记忆+原文** 一次产出 `tool_args.query` |
| 必须遍历工具列表 | **要**，但是 **摘要列表**（id + 一句 description + 参数要点），不是把整份 YAML 塞进 prompt |
| Plan 前检索 | 可选 **v2**：先用 cheap 分类器筛 3 个候选 tool 再喂给 Plan，省 token |

### 比「全程 ReAct」更专业的一点

- **单意图单工具**（查笔记、查库）：Plan 一次定 `tool_id + args` → **直接 execute** → Respond，Trace 短、可评测。
- **多步探索**（先搜笔记再查库）：`plan.multi_step=true` 或 tool 返回 `final:false` 再进 **ReAct 子图**。

---

## 4. 和当前 v1 代码的差距

| 现状 | 目标 |
|------|------|
| `rule_plan` + markers | `llm_plan` + `PlanResult` + markers fallback |
| ReAct 里写死 `ping` / 根据 plan.tool_id 部分支持 | Execute 统一读 `plan.tool_id` + `plan.tool_args` |
| 工具目录只在 YAML | Plan 前 `capabilities → catalog` 注入 prompt |

---

## 5. 实施顺序（建议）

1. **`PlanResult` schema**（`harness/workflow/plan_schema.py`）+ 单测 fixture  
2. **`build_tool_catalog()`** 从 `load_capabilities()` 生成给 LLM 的文本/JSON  
3. **`llm_plan()`**（PydanticAI + `LLMGateway`），替换 `rule_plan` 为默认，环境变量 `HARNESS_PLAN_MODE=rule|llm|hybrid`  
4. **主图**：`need_tools` 且 `tool_args` 已有 → 新增 `tool_execute_direct` 或让 ReAct 首轮只用 plan 结果  
5. **Eval**：`expect_route` + `expect_tool_id` fixtures（「搜简历」→ obsidian_search）  
6. **YAML markers**：仅 `HARNESS_PLAN_MODE=hybrid` 时作 fallback  

---

## 6. 直接回答你的方案

| 你的说法 | 评价 |
|----------|------|
| 规则匹配不够 → 要意图层 | ✅ 根本问题 |
| Plan 前遍历工具注册表 + 结合原文 | ✅ 标准 **tool-aware routing / orchestration** |
| 扩写增强 | ⚠️ 可作为 Plan 内部推理，不必单独节点 |
| solve 用 FC 转调用指令 | ✅ 更准确：**Plan 结构化输出 + Registry 执行**；FC 是实现 Plan→args 的一种方式，不是让 Respond 随便调 tool |

**更专业的业界说法**：**Orchestrator with tool routing**（结构化 Plan）+ **grounded tool execution**（注册表）+ **optional ReAct**（多步）；你文档里的 Harness 主管图本来就是这个角色，只是 Plan 节点还停留在 v0 规则。

---

## 7. 非目标（避免过度设计）

- 不让 Plan 生成任意 SQL/任意 shell（mysql 仍走白名单与只读校验）
- 不用 OpenAI Agents SDK 第二条主编排（保持 LangGraph only）
- 不把「扩写」做成与用户可见内容不一致的 hidden prompt 注入（扩写结果进 `plan.rationale` / Smith 可审计即可）