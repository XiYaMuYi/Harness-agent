# 02 五层架构

Harness v1 在运行时上分为五层。下层为上层提供能力；**Workflow 层只通过端口调用 Memory / Observability / Evaluation**，不直接耦合存储实现。

```text
┌─────────────────────────────────────────────────────────────┐
│  Evaluation Layer     离线/在线用例、Scorer、报告              │
├─────────────────────────────────────────────────────────────┤
│  Observability Layer  trace_id、span、事件、成本（可选）       │
├─────────────────────────────────────────────────────────────┤
│  Workflow Layer       主管主图 + ReAct 子图 + 路由 + 上限      │
├─────────────────────────────────────────────────────────────┤
│  Memory Layer         Working / Session / LongTerm / 摘要    │
├─────────────────────────────────────────────────────────────┤
│  State Layer          HarnessState + schema_version          │
└─────────────────────────────────────────────────────────────┘
          ▲                              ▲
          │                              │
    ToolRegistry                   SkillRegistry
    ( + MCP adapters v2+ )
```

---

## 1. 状态层（State Layer）

**职责**：单次 run 的权威数据结构；LangGraph 各节点 partial merge 的载体。

**交付物**：

- `HarnessState`（TypedDict 或 Pydantic model）
- `schema_version` 与 slice 文档（见 `05_state_schema.md`）
- `control.step_count` 递增约定

**不负责**：持久化、LLM 调用、业务字段（如 `question_id` 应放在 Skill 扩展 state 或 `output.structured_payload`）

---

## 2. 工作流层（Workflow Layer）

**职责**：编排节点与边；挂载 ReAct 子图；Worker 槽位。

**交付物**：

- `supervisor_graph`：Perceive → MemoryRecall → Plan → Route → … → ObserveEmit
- `react_subgraph`：Thought → ActionSelect → ToolExecute → Observation → Continue?
- `edges.py`：纯函数路由，单元测试友好
- 与 LangGraph 的 `StateGraph` 编译入口

**不负责**：Tool 具体实现、DB SQL、Prompt 文案硬编码在边逻辑里

---

## 3. 记忆层（Memory Layer）

**职责**：对 Workflow 暴露 **端口（Protocol）**，隐藏存储。

| 端口 | v1 建议实现 |
|------|-------------|
| `WorkingMemoryStore` | 进程内 dict 或 Redis |
| `SessionMemoryStore` | SQLite / Postgres `agent_sessions` + `agent_messages` |
| `LongTermMemoryStore` | NoOp 或 JSON 文件 |
| `Summarizer` | 截断最后 N 条；可选 LLM 摘要 |

**节点**：`MemoryRecallNode`、`MemoryWriteNode` 只调端口。

---

## 4. 观测层（Observability Layer）

**职责**：结构化事件，不污染业务 state（或只写 `obs.trace_id`）。

**事件示例**：

- `harness.run.start` / `harness.run.end`
- `harness.node.enter` / `harness.node.exit`
- `harness.react.turn`
- `harness.tool.invoke`
- `harness.verify.result`
- `harness.sandbox.result`
- `harness.memory.read` / `harness.memory.write`

**v1 交付**：`EventEmitter` + JSONL `FileSink`；预留 OTel adapter 接口。

---

## 5. 评测层（Evaluation Layer）

**职责**：批量驱动 `HarnessRuntime.turn()` 或 `run()`，对 trace 与终态打分。

**交付物**：

- `EvalDataset`（JSON fixtures）
- `EvalRunner`
- `Scorers`：route 是否正确、是否超限、SelfCheck 是否通过
- `Report`（JSON / 简易 Markdown）

**与线上一致性**：使用同一 `supervisor_graph` 编译实例，避免「评测一套、线上一套」。

---

## 6. 层间调用规则

1. Workflow 节点 → Memory / Observability 通过 **注入的依赖**（构造 HarnessRuntime 时传入）
2. Evaluation → Runtime **公开 API**，不 import 节点内部
3. State 在各节点间 **只增不改名**；废弃字段保留只读
4. 任何循环必须消耗 `step_count` 或 `react_turn`