# 主管 Agent 提示词 + LangSmith Playground

## 设计概览

| 提示词 | Hub 名称 | 何时使用 |
|--------|----------|----------|
| 核心契约（反幻觉 + 调度） | `harness-supervisor-orchestrator-rules` | 嵌入对话/工具模板 |
| 对话秘书 | `harness-supervisor-dialogue` | `dialogue_only` 路由 |
| 工具结果汇总 | `harness-supervisor-after-tools` | ReAct 结束后 → `respond` |

**对话模式**：简短、只问「你现在想做什么」，不猜测、不长篇。  
**工具模式**：只复述工具/RAG/MCP 返回的事实。  
**禁止**：编造未调用的工具结果；把本仓库 Harness 说成 Harness.io DevOps。

源码默认在 `harness/prompts/defaults.py`（可 PR 审查）；线上可改为从 LangSmith 拉取。

---

## 推到 LangSmith（一次）

```powershell
$env:LANGSMITH_API_KEY="lsv2_..."
$env:HARNESS_PROMPT_OWNER="你的LangSmith用户名"   # 推荐，Hub 名为 owner/harness-supervisor-dialogue
pip install langchain-core langsmith
python -m harness.prompts.push_to_hub
```

在 [smith.langchain.com](https://smith.langchain.com) → **Prompts** → 打开对应 prompt → **Playground** 修改 → **Save** 新版本。

---

## 运行时从 Hub 读取

`.env`：

```env
HARNESS_PROMPT_SOURCE=langsmith
HARNESS_PROMPT_OWNER=你的用户名
LANGSMITH_API_KEY=lsv2_...
```

未设置或拉取失败时 **自动回退** 到仓库内 `defaults.py`。

---

## Trace 里如何辨认用了哪条 Prompt

- LLM run 的 tags：`prompt:harness-supervisor-dialogue` 或 `prompt:harness-supervisor-after-tools`
- Metadata / inputs：`prompt_name`、`system_prompt` 预览

---

## 本地改文案（不走 Hub）

直接编辑 `harness/prompts/defaults.py`，保持占位符：

- `{orchestrator_rules}` `{history}` `{user_message}` `{tool_result}`

改完无需 push；`HARNESS_PROMPT_SOURCE=local`（默认）即可。

---

## ReAct 路径说明

`react` 子图只执行工具；**用户可见回复**统一由 **`respond`** + `harness-supervisor-after-tools` 生成（避免裸 `工具执行结果：...`）。