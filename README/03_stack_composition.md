# 03 技术栈分工与配比评估

## 1. 截图中的估算（复述）

| 组件 | 占比（估算） | 在本项目中的角色 |
|------|----------------|------------------|
| **LangGraph** | ≈ 60% | Workflow 层：主图 + ReAct 子图、条件边、步数上限、编译与 `ainvoke` |
| **PydanticAI** | ≈ 15% | 结构化输出、Tool 入参校验、部分 Plan/Verify 的 typed agent |
| **OpenAI Agents SDK** | ≈ 15% | 可选：与 OpenAI 托管工具/Handoff 对齐；或仅作 Tool 调用参考实现 |
| **自己补** | ≈ 10% | Memory 端口、观测 JSONL、评测 Runner、SandboxGate stub、SkillRegistry |

**结论（是否合理）**：**作为 v1 落地策略，整体合理**，但需在边界上收紧，避免三框架职责重叠导致「三个导演」。

---

## 2. 合理之处

1. **LangGraph 占大头**  
   你要的是可换节点/边的 Harness，这正是 LangGraph 的强项。主图 + 子图 + conditional edges 应由 LangGraph **独家**承担，不应再让 Agents SDK 再画一套图。

2. **PydanticAI 占小头**  
   适合放在：**Plan 输出 schema**、**SelfCheck 结果**、**Tool 参数校验**、**Respond 的结构化 payload**。不必用 PydanticAI 再包一整条工作流。

3. **自己补 10% 可能偏少**  
   五层里 Memory / Observability / Evaluation 的端口与适配器，加上 `HarnessRuntime` facade，实际工作量往往 **15%～25%**。若 v1 只做 in-memory Session，10% 可接受；若上 Postgres + 摘要，应上调「自己补」。

4. **Agents SDK 15% 需谨慎**  
   OpenAI Agents SDK 自带 Agent loop、handoff、部分 tracing。若与 LangGraph 同时做「主编排」，容易双轨。建议二选一：
   - **A（推荐）**：LangGraph 编排 + SDK 仅作 **某一类 Tool 或 LLM client**（若已用 OpenAI）
   - **B**：主对话用 SDK 的 `Runner`，LangGraph 只包 ReAct 子图（架构分裂，不推荐 v1）

---

## 3. 推荐边界（避免重叠）

```text
LangGraph     → 唯一 Workflow Engine（主管图 + react_subgraph）
PydanticAI    → 节点内「单次 LLM 调用 + 强类型结果」（Plan, Verify, 可选 Respond）
OpenAI SDK    → 可选 LLM 后端；或 MCP/内置工具适配，不定义主图
自研          → HarnessState、Memory 端口、EventEmitter、EvalRunner、ToolRegistry
```

| 能力 | 谁负责 | 谁不负责 |
|------|--------|----------|
| 多轮编排、子图、条件边 | LangGraph | PydanticAI Agent 全链 |
| JSON schema / 校验 | PydanticAI | LangGraph state 定义（state 用 TypedDict/Pydantic 均可） |
| Handoff 多 Agent 社交 | 不用 SDK 主能力 | v1 用 SkillRegistry + Worker 槽位 |
| Session 持久化 | 自研 Memory 适配器 | LangGraph checkpointer 可 **可选** 对接，但不替代 Session 语义 |
| Trace | 自研事件 + 可选 LangGraph debug | 评测层独立读 |

---

## 4. LangGraph Checkpointer 与 Memory 层

LangGraph 自带 **checkpoint** 可恢复图状态，适合：

- 长 run 崩溃恢复
- 时间旅行调试

本项目的 **Session 对话记忆**（用户多轮消息、业务摘要）仍建议放在 **Memory 层端口**，由 `MemoryRecall` / `MemoryWrite` 显式读写，而不是仅依赖 checkpoint 黑盒。

**推荐**：v1 Session 用 DB；checkpoint **可选** 开启用于开发调试。

---

## 5. PydanticAI 落点（具体）

| 节点 | 是否用 PydanticAI | 说明 |
|------|-------------------|------|
| Perceive | 否 | 规则规范化即可 |
| Plan | 是（推荐） | 输出 `PlanResult(route, worker_id, rationale)` |
| Respond | 可选 | 纯文本可用 gateway；要结构化再用 |
| ReAct Thought | 可选 | 可与 LangChain 工具节点并存；v1 可用简单 JSON |
| SelfCheck | 是（推荐） | `VerifyResult(passed, issues[])` |
| ToolExecute | 边界 | Tool 入参用 Pydantic model；执行在 Registry |

---

## 6. OpenAI Agents SDK 是否纳入 v1

| 选项 | 建议 |
|------|------|
| 已全栈 OpenAI + 要用官方 tracing/tools | 保留 **≤10%**：仅 LLM + 个别 Tool |
| 要多模型（DeepSeek、Anthropic 等） | v1 **不引入** SDK 编排，用统一 `LLMGateway` 自研薄封装 |
| 未来 MCP 为主 | SDK 可替换为 MCP client；与 15% 份额不冲突 |

**修订配比（推荐 v1）**：

| 组件 | 占比 | 备注 |
|------|------|------|
| LangGraph | 55%～60% | 不变 |
| PydanticAI | 15%～20% | Plan/Verify + tool args |
| 自研五层 | 20%～25% | Memory + Obs + Eval + Runtime |
| OpenAI Agents SDK | 0%～10% | 非必须；按需 |

---

## 7. 与「从零写 Runtime」对比

截图观点正确：**不必从零写 Agent Runtime**。  
「从零」部分应仅限：

- `HarnessState` 契约
- 五层端口与 Runtime facade
- Skill/Tool 注册表

循环、分支、子图、中断——交给 LangGraph。

---

## 8. 决策记录（v1 默认）

1. **主编排**：LangGraph only  
2. **结构化节点**：PydanticAI for Plan + SelfCheck  
3. **LLM**：抽象 `LLMGateway`（OpenAI 为一实现）  
4. **Agents SDK**：v1 不进入主路径；文档保留扩展位  
5. **MCP**：v2 作为 `ToolRegistry` 后端之一  

见 `07_project_structure.md` 依赖清单。