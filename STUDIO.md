# LangGraph Studio 对接（Harness 主管图）

## 结论：**可以衔接**

你截图里的 **LangChain Studio**（`smith.langchain.com/studio`，`baseUrl=http://127.0.0.1:8123`）连的是本机 **`langgraph dev`** 暴露的图。  
本项目已用 **LangGraph** 编译主管图，只需在本机用同一环境启动 dev 服务，在 Studio 里选图 **`harness_supervisor`**（不要再用示例里的单节点 `agent`）。

| 能力 | Studio | 本项目已有 |
|------|--------|------------|
| Graph 可视化 | ✅ | 主管图 + ReAct 子图 |
| Interact 跑一轮 | ✅ | 需按下面填 **Input（HarnessState）** |
| Trace | ✅ | 建议配 `LANGSMITH_API_KEY`（可选） |
| 业务 Session DB | 部分 | Studio 默认用内存 Session；CLI `HarnessRuntime` 用 SQLite/内存 |

---

## 1. 在 `D:\AI_Envs\pytorch_gpu` 安装依赖

```powershell
D:\AI_Envs\pytorch_gpu\python.exe -m pip install -U pip
cd D:\AI_Project\Surprise\Harness-agent
D:\AI_Envs\pytorch_gpu\python.exe -m pip install -r requirements.txt
D:\AI_Envs\pytorch_gpu\python.exe -m pip install "langgraph-cli[inmem]>=0.1.0"
```

**环境判断：**

- 需要 **Python ≥ 3.10**（推荐 3.11）。若 `python --version` 低于 3.10，Studio / LangGraph 可能装不上，需在 conda 里新建 3.11 环境再装 PyTorch（或只用该 env 跑 Harness、GPU 训练仍用原 env）。
- `pytorch_gpu` 里已有 **PyTorch** 与 Harness **无冲突**；Harness 默认 Mock LLM，不占用 GPU。

---

## 2. 配置 `.env`（项目根目录）

复制 `.env.example` 为 `.env`，至少：

```env
HARNESS_LLM_PROVIDER=mock
HARNESS_EVENTS_PATH=./logs/events.jsonl
```

**消除 Studio 顶部黄条（可选，用于 LangSmith Trace）：**

```env
LANGCHAIN_TRACING_V2=true
LANGSMITH_API_KEY=lsv2_pt_...
LANGCHAIN_PROJECT=harness-agent
```

没有 API Key 也能在 Studio 里 **Graph + Interact**；只是 **Trace / Runs** 不会同步到 LangSmith。

---

## 3. 启动本机图服务（8123）

```powershell
cd D:\AI_Project\Surprise\Harness-agent
$env:PYTHONPATH = "D:\AI_Project\Surprise\Harness-agent"
D:\AI_Envs\pytorch_gpu\Scripts\langgraph.exe dev
# 若无 Scripts\langgraph.exe：
D:\AI_Envs\pytorch_gpu\python.exe -m langgraph_cli dev
```

默认：**http://127.0.0.1:8123**（与截图一致）。

浏览器打开（或 Studio 里填 baseUrl）：

`https://smith.langchain.com/studio/?baseUrl=http://127.0.0.1:8123`

在 Studio 左上角 **Assistant / Graph** 下拉中选择 **`harness_supervisor`**。

---

## 4. Studio 里如何填 Input

图入口是 `perceive`，状态类型为 **`HarnessState`**。Interact 里请用 **View Raw**，粘贴 JSON（可改 `user_message`）：

```json
{
  "schema_version": "1.0",
  "meta": {
    "run_id": "00000000-0000-0000-0000-000000000001",
    "session_id": "studio-session",
    "user_id": null,
    "created_at": "2026-06-02T00:00:00+00:00",
    "model_id": null
  },
  "control": {
    "phase": "running",
    "step_count": 0,
    "max_steps": 32,
    "react_turn": 0,
    "max_react_turns": 8,
    "retry_count": 0,
    "max_retries": 2,
    "halt_reason": null
  },
  "perception": {
    "last_user_message": "你好，请介绍一下 Harness",
    "normalized_input": "",
    "attachments": []
  },
  "plan": {},
  "react": { "history": [] },
  "act": { "tool_calls": [], "worker_id": null, "worker_output": null },
  "verify": {
    "check_passed": false,
    "check_issues": [],
    "sandbox_required": false,
    "sandbox_result": null,
    "sandbox_skipped": false
  },
  "memory_refs": {
    "working_memory_id": null,
    "recalled_keys": [],
    "summary_snapshot": ""
  },
  "output": { "assistant_message": "", "structured_payload": {} },
  "obs": {
    "trace_id": "00000000-0000-0000-0000-000000000002",
    "events_buffer": []
  },
  "eval": {}
}
```

**测 ReAct / 工具：**

```text
"last_user_message": "请调用工具 ping"
```

**测 Worker：**

```text
"last_user_message": "/worker echo_worker 测试"
```

跑完后看 **`output.assistant_message`** 与各节点 Trace；本地事件仍在 `logs/events.jsonl`，也可用：

```powershell
D:\AI_Envs\pytorch_gpu\python.exe -m apps.cli.viz --last 1
```

---

## 5. 与截图里「简单 agent 图」的区别

| 截图 | Harness |
|------|---------|
| `__start__ → agent → __end__` | `perceive → memory_recall → plan → … → observe_emit` |
| Input: Messages | Input: 整份 `HarnessState`（见上） |
| 单节点 | 含 **ReAct 子图**、SelfCheck、条件边 |

切换图后 Graph 面板会显示完整主管拓扑。

---

## 6. 常见问题

1. **Studio 显示 Disconnected**  
   - 确认 `langgraph dev` 在跑、防火墙未拦 8123、`baseUrl` 为 `http://127.0.0.1:8123`（不要 https）。

2. **ImportError: harness**  
   - 在项目根执行 dev，并设置 `PYTHONPATH` 为项目根；`langgraph.json` 里 `"dependencies": ["."]` 会安装当前包。

3. **和 `HarnessRuntime` 不一致**  
   - Studio 直接 `ainvoke` 图，**不会**自动 `create_session`；多轮请在 Input 里改 `memory_refs.summary_snapshot` 或先用 CLI：`python -m apps.cli.chat`。

4. **想用 OpenAI 真模型**  
   - `.env` 设 `HARNESS_LLM_PROVIDER=openai`、`OPENAI_API_KEY=...`（需实现/启用 `harness/llm/gateway.py` 的 OpenAI 分支）。

---

## 7. 文件索引

- 图注册：`langgraph.json` → `harness_supervisor` → `harness/studio_entry.py:graph`
- 架构说明：`README/04_supervisor_workflow.md`