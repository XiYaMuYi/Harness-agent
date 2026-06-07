# 10 Agentic RAG 分步实施路线图

> 原则：**元数据轮 → 条件多轮 → 低分澄清** 优先于无脑 ReAct；多轮收进 **RAG 子图**；进度 **流式事件**（自然语言），工具 JSON 进 trace。

## 阶段总览

| 阶段 | 内容 | 状态 |
|------|------|------|
| **P1** | 进度事件 `harness.rag.stage` + CLI `-v` 显示 | 进行中 |
| **P2** | `obsidian_catalog` 元数据检索（PG 文档表） | 进行中 |
| **P3** | 检索置信度 / 低分 → `needs_clarification` + 候选列表 | 进行中 |
| **P4** | `obsidian_read_document`（用户只见标题，path 内部） | 进行中 |
| **P5** | **RAG 子图**（catalog → hybrid → read/clarify） | 进行中 |
| **P6** | 主管路由：`obsidian_*` + 模糊/低置信 → `rag_agent` 而非单步 `tool_execute` | 进行中 |
| **P7** | Query 改写（第 2 轮，绑定 `doc_path_filter`） | 完成 |
| **P8** | FastAPI SSE `progress` 通道 | 完成 |

## RAG 子图（P5）流程

```text
rag_catalog     → 列出 Top 文档（标题/文件夹，无大段正文）
rag_decide      → 置信度：够高则带 doc_path_filter 再检索；低则写 clarification 候选
rag_retrieve    → hybrid_search（可过滤 doc_path）
rag_finalize    → observation 写入 react；或 output 预填澄清话术
→ respond
```

## 环境变量

| 变量 | 默认 | 含义 |
|------|------|------|
| `HARNESS_RAG_RERANK_MIN` | `0.12` | 低于则倾向澄清（需随库校准） |
| `HARNESS_RAG_RERANK_GAP` | `0.03` | top1-top2 分差过小 → 模糊 |
| `HARNESS_RAG_MAX_ROUNDS` | `2` | 子图内最大检索轮次 |
| `HARNESS_RAG_USE_SUBGRAPH` | `true` | 知识库工具走 rag_agent |

## 整体测试

### CLI（推荐先测）

```powershell
cd D:\AI_Project\Surprise\Harness-agent
$env:PYTHONPATH = "D:\AI_Project\Surprise\Harness-agent"
$env:HARNESS_PLAN_MODE = "llm"
python -m apps.cli.chat -v
```

`-v` 会打印 `[RAG] …` 进度行（元数据 → 检索 → 改写 → 澄清）。

### API + SSE（P8）

```powershell
pip install fastapi uvicorn
python -m apps.api.main
# 另一终端：
curl -X POST http://127.0.0.1:8787/v1/sessions
curl -N -X POST http://127.0.0.1:8787/v1/turn/stream -H "Content-Type: application/json" -d "{\"session_id\":\"...\",\"message\":\"在知识库查 LangGraph\"}"
```

事件：`progress`（JSON 含 message）→ 最后 `result`（assistant_message）。