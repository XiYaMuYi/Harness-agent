# 01 设计原则

## 1. 目标

构建 **通用 Harness 运行时**，而非某一垂直业务（面试、客服、Coding）的专用 Agent。业务通过 **Skill / 子图 / Tool 注册** 接入；换业务时调整注册表与条件边，**不重写主图拓扑**。

## 2. 核心原则

| 原则 | 说明 |
|------|------|
| **编排与语义分离** | 主图只表达：感知 → 记忆召回 → 规划 → 路由 → 执行（对话 / ReAct / Worker）→ 自检 →（可选）沙盒 → 记忆写入 → 观测 |
| **ReAct 是子图** | 工具循环在 `react_subgraph` 内，有独立步数上限；主图不展开 Thought/Action/Observation 细节 |
| **Tool / Skill / MCP 可插拔** | 框架只认 `tool_id` + JSON Schema；MCP 是 Tool 的一种适配器（v2+） |
| **自检与沙盒是钩子** | v1 可 stub，但节点与 `state.verify` slice 必须存在，避免后期「塞不进」 |
| **状态分层 slice** | 单一 `HarnessState`，按命名空间划分；节点只应读写约定 slice |
| **评测与运行解耦** | Evaluation 层读 trace + 终态，不参与在线主路径 |
| **步数硬上限** | `control.max_steps`（主图）+ `control.max_react_turns`（子图），防止无限循环 |

## 3. 非目标（v1）

- 不实现面试、RAG、简历等业务 Skill
- 不要求 MCP 多进程互调
- 不追求「一个 LLM 决定所有边」；Plan 可规则 + 小模型混合

## 4. 与旧项目（Interview-Practice-App）关系

- 旧项目的 `graphs/interview_*`、`ai_service` 直调路径 **不迁入** 本仓库 v1
- 旧项目的用户、题库、向量库等 **可在 v2 以 Tool/Skill 形式对接**，不属于 Harness 核心

## 5. 成功标准（v1）

- 单 Session 多轮对话，记忆可加载/写回
- 主图完整跑通：含 ReAct 子图入口、SelfCheck、SandboxGate（可 skip）
- 观测事件可 JSONL 落盘
- 评测 Runner 对 3+ fixture 出报告