# 06 v1 里程碑与验收

## M0 — 仓库骨架

- [ ] Python 包 `harness/` 按 `07_project_structure.md` 创建
- [ ] 依赖：langgraph, pydantic, pydantic-ai（Plan/Verify）, httpx
- [ ] `HarnessState` + `initial_state()`
- [ ] 空图 compile + smoke `ainvoke`

**验收**：单测 `test_initial_state_merge`。

---

## M1 — 状态层 + 观测埋点

- [ ] slice 类型定义与 merge 工具
- [ ] `EventEmitter` + JSONL sink
- [ ] 节点装饰器 `@traced_node`（enter/exit）

**验收**：跑空图产生 `harness.run.start/end` 事件。

---

## M2 — 记忆层 + 纯对话主路径

- [ ] `SessionMemoryStore`（SQLite 或内存实现 + 接口）
- [ ] MemoryRecall / MemoryWrite 节点
- [ ] Perceive → MemoryRecall → Plan（规则：无 tool 关键词 → dialogue_only）→ Respond → MemoryWrite → ObserveEmit

**验收**：同一 `session_id` 连续 3 轮，第三轮助手能引用 Session 中前两轮用户内容（通过 recall 注入 prompt）。

---

## M3 — ReAct 子图 + ToolRegistry

- [ ] `react_subgraph` 四节点
- [ ] 注册 `ping` tool（echo）
- [ ] Plan 规则：消息含 `/tool` 或 `调用工具` → `need_tools`
- [ ] 主图 Route → ReAct → SelfCheck → MemoryWrite

**验收**：用户发「请调用工具 ping」→ trace 含 `harness.react.turn` 与 `harness.tool.invoke`。

---

## M4 — SelfCheck + 重试

- [ ] PydanticAI `VerifyResult` 或规则 Verify
- [ ] 失败回 Plan，最多 `max_retries`
- [ ] 超限 `halt_reason=verify_failed` 仍返回友好 `assistant_message`

**验收**：fixture 强制空回复 → 重试次数符合配置。

---

## M5 — SandboxGate stub + Worker 槽位

- [ ] SandboxGate skip/pass 路径
- [ ] SkillRegistry + `echo_worker` skill
- [ ] Route `delegate` → WorkerDispatch（v1 可选触发）

**验收**：注册 worker 被调用时 `act.worker_output` 非空。

---

## M6 — 评测层

- [ ] `fixtures/basic.json` ≥ 3 条
- [ ] EvalRunner + scorers（route、steps、verify）
- [ ] CI 可跑 `python -m harness.evaluation.run`

**验收**：报告 JSON 输出 pass/fail 计数。

---

## M7 — HTTP API（可选 v1.1）

- [ ] `POST /sessions`, `POST /sessions/{id}/messages`
- [ ] 仅依赖 `HarnessRuntime`

---

## 学习检查清单（自测）

完成 v1 后应能回答：

1. 主图与子图状态如何 merge？
2. Session 记忆与 LangGraph checkpoint 区别？
3. 为何 SelfCheck 在 ReAct 之后而不是每一 tool 前？
4. 新增业务 Agent 需要改哪些文件、哪些不用改？
5. 评测层如何保证与线上一致图？

---

## 明确不在 v1

- MCP 服务器
- 面试 / RAG Skill
- OpenAI Agents SDK 主编排
- 多模型路由生产配置