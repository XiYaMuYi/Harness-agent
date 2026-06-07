# 04 主管工作流与子图

## 1. 主图（Supervisor Harness）

```mermaid
flowchart TB
  START([START]) --> PER[Perceive]
  PER --> MEM_R[MemoryRecall]
  MEM_R --> PLAN[Plan]
  PLAN --> ROUTE{Route}

  ROUTE -->|dialogue_only| RESP[Respond]
  ROUTE -->|need_tools| REACT[ReActSubgraph]
  ROUTE -->|delegate| WORK[WorkerDispatch]

  REACT --> VERIFY[SelfCheck]
  WORK --> VERIFY
  RESP --> VERIFY

  VERIFY -->|fail_and_retries_left| PLAN
  VERIFY -->|pass| MEM_W[MemoryWrite]
  VERIFY -->|needs_sandbox| SANDBOX[SandboxGate]

  SANDBOX --> VERIFY

  MEM_W --> OBS[ObserveEmit]
  OBS --> END([END])
```

### 节点职责（与业务无关）

| 节点 | 输入 slice | 输出 slice |
|------|------------|------------|
| Perceive | `perception` | 规范化 `last_user_message` |
| MemoryRecall | `memory_refs` | `recalled_keys`, `summary_snapshot` |
| Plan | `plan`, `perception`, `memory_refs` | `chosen_route`, `worker_id`, `plan_steps` |
| Route | `plan` | 边函数，无状态 |
| Respond | `output` | `assistant_message` |
| ReActSubgraph | `react`, `act` | 子图完整跑完写回 |
| WorkerDispatch | `plan.worker_id` | 调用 SkillRegistry |
| SelfCheck | `verify` | `check_passed`, `check_issues` |
| SandboxGate | `verify` | `sandbox_result`（v1 可 skip） |
| MemoryWrite | `memory_refs`, `output` | 持久化会话 |
| ObserveEmit | `obs` | flush 事件 |

### Route 枚举（v1）

- `dialogue_only`：无 tool，直接 Respond
- `need_tools`：进入 ReAct 子图
- `delegate`：进入 Worker（Skill 子图），v1 可回退 Respond

### SelfCheck 失败策略

- `check_passed == false` 且 `control.retry_count < max_retries` → 回到 **Plan**（不是无限 ReAct）
- 超过 `max_retries` → 仍 MemoryWrite，但在 `output` 中带 `halt_reason=verify_failed`

---

## 2. ReAct 子图

```mermaid
flowchart LR
  T[Thought] --> A[ActionSelect]
  A --> EX[ToolExecute]
  EX --> O[Observation]
  O --> C{Continue?}
  C -->|yes| T
  C -->|no| OUT[SubgraphEnd]
```

**退出条件**（任一满足）：

1. `observation` 标记 `final=true`（由 Tool 或 Thought 约定）
2. `react.react_turn >= control.max_react_turns`
3. Plan 注入 `plan.stop_tools=true`

**状态**：子图只读写 `state.react` 与 `state.act.tool_calls`；结束时合并到主 state。

**ToolExecute**：`await tool_registry.invoke(tool_id, action_input)`，异常写入 `observation` 字符串，不抛到图外（除非不可恢复）。

---

## 3. Worker 槽位（未来子智能体）

```text
WorkerDispatch:
  skill = skill_registry.get(plan.worker_id)
  if skill is None → fallback Respond
  else → await skill.run(state) → partial state
```

Skill 可以是：

- 另一张 LangGraph 编译图
- 纯 async 函数 `(state) -> partial`

**面试复习 Agent** 将来注册为 `skill_id=interview_coach`，不改主图。

---

## 4. 自检（SelfCheck）

v1 规则示例（可叠加 LLM Verify）：

- `assistant_message` 非空
- 若调用了 tool，`tool_calls` 均有 `tool_id` 注册
- `step_count <= max_steps`
- 禁止在 `verify` 未通过时声称已执行沙盒（若 `sandbox_required`）

PydanticAI 输出：`VerifyResult { passed: bool, issues: list[str], severity }`

---

## 5. 沙盒（SandboxGate）

**目的**：对「可执行副作用」的 tool 结果做隔离验证（代码运行、写文件、外部 API）。

v1：

```python
async def sandbox_gate(state) -> dict:
    if not state.get("verify", {}).get("sandbox_required"):
        return {"verify": {**state["verify"], "sandbox_skipped": True}}
    # v2: delegate to sandbox adapter
    return {"verify": {**state["verify"], "sandbox_result": {"status": "skipped"}}}
```

业务 Skill 若需真沙盒，在注册 Tool 时标记 `requires_sandbox=True`，Plan 路由时设置 `sandbox_required`。

---

## 6. 步数与重试预算

| 键 | 默认 | 说明 |
|----|------|------|
| `control.max_steps` | 32 | 主图每节点 +1 |
| `control.max_react_turns` | 8 | 子图内每轮 +1 |
| `control.max_retries` | 2 | SelfCheck 失败回 Plan |
| `control.max_plan_retries` | 2 | 与 verify 共用或独立 |

**硬停止**：任一超限 → `halt_reason` + ObserveEmit + END（可选仍写 Memory 用户可见消息）。

---

## 7. 与 LangGraph 映射

```text
supervisor_graph.py   → build_supervisor() -> compiled
react_subgraph.py     → build_react() -> compiled
                      → supervisor.add_node("react", react_graph)
edges.py              → route_after_plan, route_after_verify, ...
```

条件边 **必须是纯函数**，便于评测层单测。