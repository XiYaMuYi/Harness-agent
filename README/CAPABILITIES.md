# 能力注册表（结构化配置）

## 是不是写在代码里？

**不是。** 能力清单在 **YAML 文件**里，运行时按路径加载；Python 只负责「按 module 路径 import 并注册」。

| 项目 | 说明 |
|------|------|
| **默认路径** | 项目根 `config/capabilities.yaml` |
| **覆盖路径** | 环境变量 `HARNESS_CAPABILITIES_PATH` |
| **热插拔** | 某条设 `enabled: false` 即不注册，无需改代码 |
| **密钥/路径** | YAML 里写 `${HARNESS_OBSIDIAN_VAULT}` 等，从 `.env` 解析 |

Obsidian / MySQL 的**实现**在 `harness/tools/*.py`，**是否启用、触发词、连接参数**在 YAML。

---

## 你的环境（示例 `.env`）

```env
HARNESS_OBSIDIAN_VAULT=D:\AI_Project\Al_learn\vault
HARNESS_OBSIDIAN_INDEX_DIR=D:\AI_Project\Al_learn\vault\.harness_rag_index

HARNESS_MYSQL_HOST=127.0.0.1
HARNESS_MYSQL_PORT=3306
HARNESS_MYSQL_USER=你的用户
HARNESS_MYSQL_PASSWORD=你的密码
HARNESS_MYSQL_DATABASE=要连的库名
```

说明：`D:\AI_Project\MySQL8` 是 **MySQL 安装目录**，连接用 **host/port + 账号 + database 名**，不是填安装路径。

---

## 已注册工具（默认）

| id | 作用 | 触发词示例 |
|----|------|------------|
| `ping` | 冒烟 | ping、调用工具 |
| `obsidian_search` | Vault RAG（关键词+索引） | 笔记、知识库、obsidian |
| `mysql_query` | 只读 SELECT | mysql、sql、查表 |

| skill id | 作用 |
|----------|------|
| `echo_worker` | 示例 Worker |

Plan 规则：用户句子里包含 `plan_markers` 中任一词 → 路由到对应 tool / skill。

---

## 新增一个能力

1. 在 `harness/tools/` 或 `harness/skills/` 写 `async def xxx(action_input, config)` 或 `async def run(state)`  
2. 在 `config/capabilities.yaml` 增加一段 `module: harness.tools.xxx:fn`  
3. 重启 CLI / Runtime  

---

## 索引

- 首次 `obsidian_search` 会在 `HARNESS_OBSIDIAN_INDEX_DIR` 生成 `chunks.jsonl`（可能较慢）  
- 改 vault 后删索引目录可强制重建