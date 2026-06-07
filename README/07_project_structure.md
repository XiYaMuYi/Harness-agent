# 07 项目结构与运行时

## 1. 目录（目标）

```text
Harness-agent/
  README/                 # 架构文档（本目录）
  README.md               # 索引
  pyproject.toml
  harness/
    __init__.py
    runtime.py            # HarnessRuntime: create_session, turn
    state/
      schema.py           # HarnessState, initial_state
      merge.py
    workflow/
      supervisor_graph.py
      react_subgraph.py
      edges.py
      nodes/              # perceive, plan, respond, ...
    memory/
      ports.py            # Protocols
      session_sqlite.py
      working_memory.py
    tools/
      registry.py
      builtins/ping.py
    skills/
      registry.py
    verify/
      self_check.py
      sandbox_gate.py
    observability/
      events.py
      sinks.py
    evaluation/
      runner.py
      scorers.py
      fixtures/
    llm/
      gateway.py          # 统一 LLM；OpenAI 为实现之一
  tests/
  apps/
    api/                  # 可选 FastAPI
      main.py
```

## 2. 唯一运行时入口

```python
class HarnessRuntime:
  def __init__(self, *, memory, tools, skills, emitter, graph_compiled): ...

  async def create_session(self, user_id: str | None = None) -> str: ...

  async def turn(self, session_id: str, user_message: str) -> TurnResult:
      """
      1. load session messages -> memory_refs
      2. initial_state + merge
      3. await graph.ainvoke(state)
      4. persist assistant message
      5. return TurnResult(message, trace_id, halt_reason)
      """
```

**禁止**：API 路由、CLI 直接 `ainvoke` 绕过 Runtime（测试除外）。

## 3. 依赖建议（pyproject）

| 包 | 用途 |
|----|------|
| langgraph | Workflow |
| langchain-core | 可选，仅 message 类型；能不用则少用 |
| pydantic >= 2 | State + tools |
| pydantic-ai | Plan, SelfCheck 节点 |
| httpx | LLM HTTP |
| aiosqlite / sqlalchemy | Session memory |
| fastapi | 可选 API |

**v1 默认不装**：`openai-agents`（Agents SDK），除非明确采用 OpenAI 专用 tool。

## 4. 配置（环境变量）

```text
HARNESS_LLM_PROVIDER=openai|anthropic|...
HARNESS_LLM_MODEL=...
HARNESS_DB_URL=sqlite+aiosqlite:///./data/harness.db
HARNESS_EVENTS_PATH=./logs/events.jsonl
HARNESS_MAX_STEPS=32
HARNESS_MAX_REACT_TURNS=8
```

## 5. 开发顺序

严格按 `06_v1_milestones.md` M0→M6；每里程碑合并主分支前跑 evaluation fixtures。

## 6. 文档维护

架构变更时 **先改 README/** 再改代码；`schema_version`  bump 时同步 `05_state_schema.md`。