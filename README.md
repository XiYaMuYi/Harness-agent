# Harness-agent

通用 **Harness 范式** 智能体运行时：主管型 Agent v1 先打通对话与五层架子；业务（面试复习等）以后以 **Skill / 子图 / Tool 注册** 接入，**不重写主图**。

架构文档目录：**[README/](README/)**（实现与演进以这里为准，不写在 Interview-Practice-App 仓库内。）

| 文档 | 内容 |
|------|------|
| [01_design_principles.md](README/01_design_principles.md) | 设计原则、与业务解耦 |
| [02_five_layers.md](README/02_five_layers.md) | 状态 / 工作流 / 记忆 / 观测 / 评测 |
| [03_stack_composition.md](README/03_stack_composition.md) | **LangGraph / PydanticAI / Agents SDK 分工与配比是否合理** |
| [04_supervisor_workflow.md](README/04_supervisor_workflow.md) | 主管主图、ReAct 子图、自检、沙盒钩子 |
| [05_state_schema.md](README/05_state_schema.md) | `HarnessState` 分层 slice |
| [06_v1_milestones.md](README/06_v1_milestones.md) | v1 里程碑 M0–M7 |
| [07_project_structure.md](README/07_project_structure.md) | 代码目录、`HarnessRuntime` |

## 技术选型（简答）

截图中的 **LangGraph ≈60% + PydanticAI ≈15% + OpenAI Agents SDK ≈15% + 自研 ≈10%** 作为拼 Harness v1 的思路 **总体合理**；详见 [03_stack_composition.md](README/03_stack_composition.md)。

**v1 收紧建议**：

- **LangGraph**：唯一主编排（主图 + ReAct 子图）。
- **PydanticAI**：主要用于 Plan / SelfCheck 等强类型节点，不替代整张图。
- **OpenAI Agents SDK**：v1 **可不进主路径**（避免与 LangGraph 双编排）；需要时再作 LLM/工具适配。
- **自研**：五层端口 + Runtime + 评测，工作量建议按 **20%～25%** 预留，而非 10%。

## 当前状态

- [x] 架构文档（README/）
- [x] v1 骨架与主管图（M0–M6 主体）：`harness/` + CLI + 评测

### 本地运行

```bash
# Python 3.11+ 推荐
pip install -r requirements.txt
set PYTHONPATH=%CD%          # Windows
# export PYTHONPATH=.        # Linux/macOS

python -m pytest tests -q
python -m harness.evaluation.run

# 多轮对话（-v 打印 harness 事件）
python -m apps.cli.chat -v

# 可视化最近一次 trace（读 logs/events.jsonl）
python -m apps.cli.viz --last 1
```

环境变量见 `harness/config.py`（默认 `HARNESS_LLM_PROVIDER=mock`，无需 API Key）。