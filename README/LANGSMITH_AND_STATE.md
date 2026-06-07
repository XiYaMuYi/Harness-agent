# LangSmith 怎么用？和 Harness 的 state / 记忆 是什么关系

## 一、先分清三条「观测线」

| 看什么 | 用什么 | 能看到什么 |
|--------|--------|------------|
| **LangGraph 节点怎么跑** | LangSmith / Studio（`langgraph dev` + Trace） | 每个 node 的 run、耗时、**整份 state 的 diff**（若 Input 正确） |
| **Harness 业务事件** | `logs/events.jsonl` + `python -m apps.cli.viz` | `harness.node.enter`、`memory.read`、`tool.invoke` 等 |
| **记忆持久化长什么样** | CLI **`/memory`** + **`/state`** | Session 库里存了什么；本轮结束 `HarnessState` 各 slice |

Smith **不会**自动帮你画「Session DB 表结构」或「未来会变成什么样」——那是 **Memory 层 + 你的存储实现**；Smith 只记录 **每次图执行** 时 LangGraph 里的 state。

---

## 二、为什么你在 Smith 里「看不出输入输出流程」？

常见原因：

### 1. Studio 里 Input 是空的 `{}`

截图里 Input 只有 `1  {}`，图几乎没吃到 `perception.last_user_message`，Trace 里也没有有意义的「用户问 → 助手答」链路。

**正确用法（Interact / Graph）**：

1. 本机：`langgraph dev`（8123）
2. Studio 选图 **`harness_supervisor`**
3. Input 切 **RAW**，粘贴 `STUDIO.md` 里的完整 **HarnessState** JSON，至少改：

```json
"perception": {
  "last_user_message": "你好，请介绍本仓库的 Harness 运行时",
  "normalized_input": "",
  "attachments": []
}
```

4. 点 **Submit**
5. 点 **Trace** 标签 → 点某次 run → 展开各 node → 看 **Input / Output state**

### 2. 你用 CLI 聊天，却在 Smith 里找「刚才那句」

`python -m apps.cli.chat` 的 run **默认不会**出现在你浏览器里开的 Studio 那个 Thread，除非：

- `.env` 里 `LANGCHAIN_TRACING_V2=true` 且 `LANGSMITH_API_KEY` 正确  
- LangGraph 会把 trace 打到 **LangSmith 网站 → Tracing**，而不是 Studio 右侧 Chat

到 [smith.langchain.com](https://smith.langchain.com) → **Tracing** → 按时间找 run → 点进 graph。

### 3. Smith 的「Memory」按钮 ≠ 我们的 Session 记忆

Studio 图上的 **Memory** 是 LangGraph **Checkpointer / store**（框架级），  
本项目 v1 的 **多轮对话记忆** 在 **MemoryRecall / MemoryWrite + SQLite/内存**，见下节。

---

## 三、记忆在代码里「存成什么样」？「未来」会怎样？

### 持久化（跨轮）— Session Memory

- **写入**：`MemoryWrite` 节点 → `SessionMemoryStore.append_message(session_id, role, content)`
- **读出**：下一轮 `MemoryRecall` → `get_messages` → 拼成 `memory_refs.summary_snapshot` 字符串
- **存储位置**：默认 `HARNESS_DB_PATH` 的 SQLite 表 `agent_messages`（或内存实现）

CLI 随时查看：

```text
/memory
```

### 单轮运行态 — HarnessState

每一句用户话 = **一次新 run**：

1. `initial_state(session_id, user_message)` — `step_count` 等归零  
2. 图跑完得到终态 — `perception` / `plan` / `output` / `memory_refs` / …  
3. 终态 **不会整份写入 DB**；只有 **消息文本** 写入 Session

CLI 查看上一轮终态：

```text
/state        # 常用 slice
/state full   # 含 react/act/obs 等
```

### 「未来会变成什么样」

- **Session**：每轮多 2 条（user + assistant），`summary_snapshot` 越来越长（v1 未做摘要压缩时）  
- **state**：每轮仍是「新 run + recall 注入」，不是把上一轮 state 原样存 DB  
- v2 可加：LongTermMemory、WorkingMemory、LLM 摘要 — 见 `05_state_schema.md`

---

## 四、推荐工作流（结合你当前环境）

### A. 日常多轮 + 看清记忆/state（推荐）

```powershell
python -m apps.cli.chat -v
```

- 聊几句后输入 `/memory` 看 DB 里消息列表  
- 输入 `/state` 看上一轮图终态里 `memory_refs`、`output`  
- 输入 `/trace` 看 `harness.*` 事件（或看 `logs/events.jsonl` + `python -m apps.cli.viz --last 1`）

### B. 在 Smith 里看「节点级 I/O」

1. `langgraph dev` + Studio 连 8123  
2. **必须用完整 HarnessState 当 Input**（见 `STUDIO.md`）  
3. Trace 里点开 `memory_recall` / `respond` / `memory_write` 看 state 变化  
4. 顶栏若仍提示 API key：在 **跑 dev 的终端** 的 `.env` 配置 `LANGSMITH_API_KEY`（与 DashScope Key 无关）

### C. 在 Smith 网站看 CLI 产生的 trace

`.env`：

```env
LANGCHAIN_TRACING_V2=true
LANGSMITH_API_KEY=lsv2_...
LANGCHAIN_PROJECT=harness-agent
```

再跑 CLI；上 Smith → **Tracing** 筛选 project。

---

## 五、和截图里「助手像 DevOps Harness」的关系

那是 **模型按常识理解 “Harness”**，不是 Smith 的 bug。  
要在回复里固定「本仓库 = Agent 运行时 Harness」，需改 `harness/workflow/nodes/respond.py` 的 system prompt（与 Smith 无关）。

---

## 六、快速对照

| 你想看 | 操作 |
|--------|------|
| 用户/助手原文存在哪 | CLI `/memory` |
| 本轮 plan、route、注入的记忆片段 | CLI `/state` |
| 节点级执行与 state diff | Studio 完整 Input + Trace，或 Smith Tracing |
| Harness 自定义事件 | `logs/events.jsonl` 或 `/trace` |

---

## 七、LangSmith 已集成的 `harness.*` 元数据（v1）

开启 `LANGCHAIN_TRACING_V2=true` 且 `LANGSMITH_API_KEY` 正确后，**无需改节点代码**即可在 Smith 每个 run 的 **Metadata** 里筛选/查看：

| 元数据键 | 何时出现 | 含义 |
|----------|----------|------|
| `harness.session_id` / `run_id` / `trace_id` | 根 run + 各节点 | 会话与单次 turn |
| `harness.user_message` | 根 run、`perceive`/`respond` 等 | 本轮用户输入（截断） |
| `harness.chosen_route` | `plan` 退出后 | `dialogue_only` / `need_tools` / `delegate` |
| `harness.routing.after_plan` | `plan` | 下一跳边名 |
| `harness.memory.summary_snapshot` | **`memory_recall`** | 注入模型的会话记忆全文（截断） |
| `harness.memory.recalled_count` | `memory_recall` | 召回条数 |
| `harness.memory.operation` | `memory_recall` / `memory_write` | `read` / `write` |
| `harness.assistant_message` | `respond` / `memory_write` 等 | 助手回复预览 |
| `harness.verify.passed` / `issues` | `self_check` | 自检结果 |
| `harness.routing.after_verify` | `self_check` | 下一跳（memory_write / retry_plan / sandbox） |
| `harness.react.*` | ReAct 子图节点 | thought / action / observation |
| `harness.tool.*` | `harness.tool.{id}` 子 span | 工具入参/出参预览 |
| `harness.llm.*` | `harness.llm.{model}` 子 span | system/user/response 预览 |

**Tags**（便于 Smith 过滤）：`harness`、`harness.turn`、`node:memory_recall`、`route:need_tools`、`tool:ping`、`llm` 等。

**实现位置**：

- 节点：`harness/observability/tracing.py`（`@traced_node` 进入/退出各写一次 metadata）
- 根 run：`harness/runtime.py` → `run_config_for_turn()`
- LLM：`harness/observability/smith_spans.py` → `run_llm_trace`（`respond` 调用）
- Tool：`ToolRegistry.invoke` → `run_tool_trace`

Smith UI 建议：打开某次 trace → 左侧点 **`memory_recall`** → 右侧 **Metadata** 看 `harness.memory.summary_snapshot`；点 **`respond`** 下子 run **`harness.llm.*`** 看模型输入输出预览。

**预览长度**：环境变量 `HARNESS_SMITH_PREVIEW_CHARS`（默认 2500）。

### 列表页的 Input / Output 列（你看到的「只有输出没有输入」）

Smith **表格列**读的是每个 run 的 **`inputs` / `outputs` 字段**，不是 Metadata。

| Run 名称 | Input 列应显示 | Output 列应显示 |
|----------|----------------|-----------------|
| `harness.turn:…` | `user_message`、session_id | `assistant_message`、`chosen_route` |
| `harness.llm.qwen…` | `system_prompt`、`user_message` | `assistant_message` |
| `memory_recall` 等节点 | `user_message`、`memory_snapshot`（进入时） | `summary_snapshot`（退出时） |
| 名为 `LangGraph` 的行 | 可能是 `1.0`（框架把 `schema_version` 当标量） | 同上 — **点进子 run `harness.turn` 或具体 node** |

v1 已在 `annotate_current_run(..., inputs=..., outputs=...)` 与 `@traceable` 参数上写入上述字段；**更新代码后重新跑一轮 chat** 再刷新 Tracing 列表。

若 LLM 行 Input 仍空，确认已拉取最新 `harness/observability/smith_spans.py`（`system_prompt` / `user_message` 为函数参数）。)