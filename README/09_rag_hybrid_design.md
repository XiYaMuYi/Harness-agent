# 09 Obsidian Vault 混合 RAG 设计（适配本库，非堆砌）

> 基于对 `D:\AI_Project\Al_learn\vault` 的抽样：MOC 导航、Lesson 长文、Concept 短笔记、wikilink/双链。  
> 目标：**稀疏 + 稠密 + 结构父子 + 意图决定「段落 / 整篇 / 再生成」**，可插 Harness `obsidian_search` / 新工具。

---

## 1. 你这套库「是什么类型」

| 类型 | 路径特征 | 典型大小 | 检索该怎么对待 |
|------|----------|----------|----------------|
| **MOC / 知识地图** | `01_MOC/**` | 几 KB～十几 KB | **导航层**：找链接、找「简历文档在哪」，不宜当正文唯一来源 |
| **Lesson / 教材章** | `02_Lessons/**`，含 hello-agents 大章 | 50～110 KB/文件 | **按标题层级切**；默认检索 **节（H2/H3）**；整章仅在高意图「通读」时加载 |
| **Concept 卡片** | `03_Concepts/**` | 2～6 KB | **整卡或按 H2** 即可，常可 **父=整文件** |
| **个人产物（简历等）** | 如 `02_Lessons/04-个人简历.md`、`*简历*`、`*CV*` | 通常 <30 KB | **整篇原文** 优先，不做碎块打分糊弄用户 |
| **空/占位** | `redis 手册.md` 0 字节等 | — | 索引时 **跳过或标记 empty** |

结论：**一种切分策略不够**。需要 **结构化分块 + 三种召回粒度（段 / 节 / 篇）+ 意图路由**。

---

## 2. 分块（Indexing）：先文档，再标题树，再必要时细切

### 2.1 解析规则（Markdown / Obsidian）

1. **文档节点（Parent-0）**  
   - `doc_id` = vault 内相对路径（如 `02_Lessons/04-个人简历.md`）  
   - 元数据：文件名、第一个 `# 标题`、frontmatter（若有 `tags`/`aliases`）、出链 `[[wikilink]]`、入链可异步建  

2. **标题节点（Parent-1…n）**  
   - 按 `#`～`######` 切 **section 树**（标准 Markdown 标题行）  
   - 每个节点：`heading_path`（如 `个人简历 > 项目经历`）、`level`、`char_start/end`、`body`  
   - **不在标题中间** 用 1200 字滑动窗（当前 v1 的问题根源）

3. **叶子块（仅当节内过长）**  
   - 若某 section 正文 **> 目标上限**（建议 **800～1200 中文字符** 或 **512 token** 量级，按你 embedding 模型定）  
   - 在 **该 section 内部** 按段落 `\n\n` 再切，带 **overlap 1 段**  
   - 每叶子 **必挂** `parent_section_id` 与 `doc_id`

4. **MOC 特殊处理**  
   - 块仍可索引（便于搜「面试专项」），但增加字段 `doc_role: moc | lesson | concept | artifact`  
   - `artifact`：简历、作品集等（路径规则 + 手动配置名单）

### 2.2 建议的「三类索引记录」

| 索引类型 | 存什么 | 用途 |
|----------|--------|------|
| **Doc 摘要** | 每文件 1 条：标题 + 前 500 字 + 子标题列表 | 意图「找哪篇」、父子召回的 **父** |
| **Section** | 每个 H1/H2（必要时 H3）一条 | **混合检索主战场** |
| **Paragraph** | 仅超长节的子块 | 精确定位段落 |

**父子关系**：Paragraph → Section → Document（向上聚合时 **用父 section 全文** 或 **整 doc**，由意图决定）。

---

## 3. 存储与组件（合理默认，二选一即可）

你已有：Docker、本地 embedding、reranker、Postgres(pgvector) 或 Qdrant。

### 推荐组合 A（省心，和 MySQL 业务库分离）

```text
Qdrant (Docker)     → 稠密向量 + payload 过滤（path, doc_role, heading_path）
Meilisearch / Tantivy 或 Qdrant sparse  → 稀疏（若 Qdrant 1.10+ 稀疏向量可单栈）
本地 embedding 服务  → 对 Section（+ 可选 Paragraph）编码
本地 reranker       → 对融合后的 Top-N 重排
索引元数据 SQLite   → doc/section 树、文件 mtime、索引版本（仍在 vault 旁或 data/）
```

### 推荐组合 B（你已重度用 Postgres）

```text
Postgres + pgvector  → 向量
Postgres tsvector    → 稀疏（中文可用 zhparser 或 pg_jieba，或应用层 BM25 写回）
同一库不同 schema    → 不与 Harness Session 表混用
```

**不必** 为 RAG 再上 Elasticsearch，除非你已经有一套在跑。

### 索引落盘位置（建议）

```text
D:\AI_Project\Al_learn\vault\.harness_rag\     # 或 HARNESS_OBSIDIAN_INDEX_DIR
  manifest.json          # vault 路径、模型版本、块数量
  tree.sqlite            # doc/section/paragraph 树 + mtime
  # 向量在 Qdrant collection: harness_obsidian_sections
```

**增量**：对比文件 `mtime`；变更文件 **只重建该 doc 子树**（Obsidian 日常改笔记够用）。

---

## 4. 检索流程（混合 + 父子 + 意图）

### 4.1 总览

```text
Query（来自 Plan tool_args.query + 用户原话）
  → [1] 意图/粒度分类（轻量规则 + 可选小模型）
  → [2] 并行召回
        ├─ 稀疏：BM25(title + heading_path + body)
        ├─ 稠密：embedding(query) vs section 向量
        └─ 结构：路径/别名/wikilink 精确（简历、04-个人简历）
  → [3] RRF 融合（或 weighted sum）→ Top 50～80
  → [4] Reranker → Top 8～15
  → [5] 父子扩展（按意图）
  → [6] 组装 Context → 交 Respond（G：再生成）
```

### 4.2 意图 → 拿什么（核心）

| 意图 | 识别信号（示例） | 召回与扩展 | 给 LLM 的上下文 |
|------|------------------|------------|-----------------|
| **artifact_full** | 简历、履历、CV、全文、整篇、发给你看 | **路径解析** `*简历*.md`、MOC 链 `[[04-个人简历]]` → **读整文件**；向量仅作确认 | **整篇 md**（设 token 上限，简历通常可全文） |
| **section_qa** | 某章、某概念、什么是、如何、对比 | 混合检索 **Section**；命中 Paragraph 则 **替换为父 Section 文本** | Top 3～5 sections + `heading_path` |
| **navigate** | 在哪、知识地图、目录、相关笔记 | 提高 **MOC/doc 摘要** 权重；返回 **链接列表 + 一句话** | 短，避免把 MOC 当正文 |
| **study_deep** | 通读、详解、第八章 | 允许 **多 section** 同 doc；必要时 **顺序拼接** 同一文件内章节 | 按标题顺序 pack，总 token 预算 |

**「简历」类**：默认 **`artifact_full`**，不走「简历二字命中 NER 笔记里一段话」的笑话路径。

意图分类可放在：

- **Plan `tool_args`**：`retrieval_mode: full_doc | sections | navigate`（LLM Plan 输出）  
- **规则兜底**：含 `简历|履历|全文|整篇` → `full_doc`

### 4.3 稀疏 + 稠密如何配合

| 通道 | 查什么 | 何时占优 |
|------|--------|----------|
| **稀疏 BM25** | 专有名词、英文、章节号、路径片段、wikilink 锚文本 | 「Agentic-RL」「第四章」「04-个人简历」 |
| **稠密向量** | 语义改写、口语问法 | 「怎么学智能体」「面试要准备啥」 |
| **结构** | `aliases`、文件名、frontmatter tags | 强精确 |

**融合**：RRF `score = Σ 1/(k+rank_i)`，k≈60；或 `0.4*bm25_norm + 0.6*cos_sim`。

**Reranker**：对 **query + section 标题路径 + 正文前 512 字** 交叉编码，取 Top-K。**全库线性扫分** 只留给 v1 过渡，混合索引上线后废除。

### 4.4 父子召回（Parent-Child）

1. 检索在 **叶子（Section 或 Paragraph）** 上做。  
2. Rerank 后若同一 `doc_id` 多段命中 → **合并为同一父下的有序 sections**。  
3. 若最高分段 `score` 仍低但意图是 `artifact_full` → **直接 `load_document(doc_id)`**。  
4. 返回给工具的统一结构：

```json
{
  "mode": "sections | full_doc | navigate",
  "doc_id": "02_Lessons/04-个人简历.md",
  "sections": [{"heading_path": "...", "text": "..."}],
  "full_text": null,
  "citations": ["path#heading"]
}
```

Harness **Respond** 只消费 `observation` 里 **引用标注** 的事实（你已有 after-tools 提示词）。

---

## 5. 与 Harness 的接口（可拔插）

| 工具 id | 行为 |
|---------|------|
| `obsidian_search` | 混合检索默认入口 → 返回 sections / citations |
| `obsidian_read_document`（建议新增） | `path` 或 `doc_id` → **全文**（给 `artifact_full`） |
| `obsidian_resolve_link`（可选） | 解析 `[[note]]` → path（MOC 点击链） |

Plan 在 `llm` 模式下根据 catalog 描述选工具 + `retrieval_mode`。

**G（生成）**：仍在 **Respond**；RAG 只负责 **R**，不把生成塞进索引。

---

## 6. 实施阶段（避免一次堆满）

| 阶段 | 内容 | 验收 |
|------|------|------|
| **R1** | Markdown 标题树分块 + `tree.sqlite` + 路径读全文 | 「拿出简历」→ 返回 `04-个人简历.md` 全文 |
| **R2** | 稠密向量进 Qdrant/pgvector + BM25 稀疏 + RRF | 口语问题命中正确 **节** |
| **R3** | Reranker + 父子扩展 + `retrieval_mode` | Smith 里 citation 稳定、少误命中 NER「简历解析」 |
| **R4** | 增量索引 + watch（可选） | 改笔记后 1 分钟内可搜到 |
| **R5** | 评测集 `eval/rag_fixtures.json`（10～20 问） | CI 回归 |

**全量级** 指 R2+R3 上线；R1 就能明显改善「简历」体验。

---

## 7. 针对你库的具体策略（不是通用论文）

1. **hello-agents 巨章**：只索引 **Section**；用户问「第八章」时 **稀疏加权 heading_path** + 章节号正则。  
2. **知识地图**：`doc_role=moc`，检索时 **降权正文、加权 outlinks**；「简历在哪」→ 返回 **链到 `04-个人简历` 的条目 + read_document**。  
3. **Concept 卡**：单文件可 **一节一向量**；问概念时 section 足够。  
4. **双链**：索引阶段解析 `[[...]]`，建 `link_table(src, dst)`，navigate 意图走 **图扩展 1 hop**（可选，后期）。  

---

## 8. 和当前 v1 的对比

| 当前 v1 | 本设计 |
|---------|--------|
| 1200 字滑动窗 | 标题树 + 超长节才段落切 |
| 全库扫 + 词交集 | BM25 + 向量 + RRF + rerank |
| 无父子 | Section/Doc 扩展 |
| 简历=命中「简历」二字 | `artifact_full` + 路径/链解析 |
| `chunks.jsonl` 唯一存储 | `tree.sqlite` + 向量库 |

---

## 9. 你需要拍板的 3 个配置（实现前）

1. **向量库**：Qdrant（Docker）还是 **Postgres pgvector**（若你已有 PG 实例）？  
2. **Embedding / Reranker**：模型名与调用方式（本地 HTTP 端口？GPU 环境 `pytorch_gpu`？）  
3. **简历/artifact 名单**：仅路径 glob（`*简历*`, `*CV*`）+ 知识地图固定链，是否还要 YAML 白名单？

确认后可按 **R1→R2** 在 `harness/tools/obsidian_rag/` 下重构，保持 `obsidian_search` 对外 JSON 形状兼容。

---

## 10. 学习价值（对应你的目标）

- **工程**：结构化分块、混合检索、rerank、意图→上下文预算，是 RAG 落地主课。  
- **Harness**：Plan 选 `retrieval_mode` + tool，Respond 只 grounded 生成——职责清晰。  
- **不过度**：MOC 与巨章分策略；不强行上 ES/多 Agent 检索。