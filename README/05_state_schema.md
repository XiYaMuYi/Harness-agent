# 05 HarnessState Schema

单一状态对象 `HarnessState`，`total=False`（TypedDict）或 Pydantic `model_config = extra forbid` 按 slice 分组。  
**schema_version**：当前 `1.0`。

---

## 1. 顶层结构

```yaml
schema_version: "1.0"
meta:       { ... }
control:    { ... }
perception: { ... }
plan:       { ... }
react:      { ... }
act:        { ... }
verify:     { ... }
memory_refs:{ ... }
output:     { ... }
obs:        { ... }
eval:       { ... }   # 仅评测 run 时写入
```

---

## 2. slice 字段表

### meta

| 字段 | 类型 | 说明 |
|------|------|------|
| run_id | str | UUID |
| session_id | str | 会话 |
| user_id | str \| null | 多租户预留 |
| created_at | ISO8601 | |
| model_id | str \| null | 本轮主模型 |

### control

| 字段 | 类型 | 说明 |
|------|------|------|
| phase | str | `idle` \| `running` \| `done` \| `error` |
| step_count | int | 主图步数 |
| max_steps | int | 默认 32 |
| react_turn | int | 子图轮次 |
| max_react_turns | int | 默认 8 |
| retry_count | int | verify 重试 |
| max_retries | int | 默认 2 |
| halt_reason | str \| null | 停止原因 |

### perception

| 字段 | 类型 | 说明 |
|------|------|------|
| last_user_message | str | 本轮用户输入 |
| normalized_input | str | 清洗后 |
| attachments | list[dict] | v1 可空 |

### plan

| 字段 | 类型 | 说明 |
|------|------|------|
| intent_label | str | 粗分类 |
| chosen_route | str | `dialogue_only` \| `need_tools` \| `delegate` |
| worker_id | str \| null | Skill 注册 id |
| plan_steps | list[str] | 可读计划 |
| stop_tools | bool | 强制结束 ReAct |
| confidence | float \| null | 可选 |

### react

| 字段 | 类型 | 说明 |
|------|------|------|
| thought | str | 当前轮 |
| action | str | tool 名或 `finish` |
| action_input | dict | |
| observation | str | tool 返回 |
| history | list[dict] | 子图内多轮 |

### act

| 字段 | 类型 | 说明 |
|------|------|------|
| worker_id | str \| null | |
| worker_output | dict \| null | |
| tool_calls | list[dict] | `{tool_id, input, output, error}` |

### verify

| 字段 | 类型 | 说明 |
|------|------|------|
| check_passed | bool | |
| check_issues | list[str] | |
| sandbox_required | bool | |
| sandbox_result | dict \| null | |
| sandbox_skipped | bool | |

### memory_refs

| 字段 | 类型 | 说明 |
|------|------|------|
| working_memory_id | str \| null | |
| recalled_keys | list[str] | |
| summary_snapshot | str | 注入 Plan/Respond |

### output

| 字段 | 类型 | 说明 |
|------|------|------|
| assistant_message | str | 返回用户 |
| structured_payload | dict | Skill 扩展 |

### obs

| 字段 | 类型 | 说明 |
|------|------|------|
| trace_id | str | |
| events_buffer | list[dict] | ObserveEmit 前累积 |

### eval（离线）

| 字段 | 类型 | 说明 |
|------|------|------|
| expected_route | str \| null | fixture |
| labels | dict | scorer 用 |

---

## 3. 节点写权限约定

| slice | 可写节点 |
|-------|----------|
| perception | Perceive |
| plan | Plan |
| react, act | ReAct 子图 |
| act.worker_* | WorkerDispatch |
| verify | SelfCheck, SandboxGate |
| memory_refs | MemoryRecall, MemoryWrite |
| output | Respond, Worker, ReAct（若 final） |
| control | 所有节点可递增 step_count；仅 Runtime 设 phase |

---

## 4. 扩展业务状态

**禁止**在 Harness 核心 slice 增加 `question_id` 等。

允许：

1. `output.structured_payload` 内 Skill 自定义
2. 注册 Skill 时 `state_extensions: dict` merge（v2）
3. 并行 `SkillState` 由 Skill 子图私有（推荐 v2）

---

## 5. 初始 state 工厂

```python
def initial_state(session_id: str, user_message: str, *, user_id=None) -> HarnessState:
    ...
```

每轮 `turn()` 只追加 `perception.last_user_message`，`control.phase=running`，`step_count` 由 Runtime 在 run 开始归零或累计（文档约定：**每 user message 一次 run，step_count 归零**）。