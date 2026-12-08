# PRD-10：底层知识库与知识管理引擎

> **状态：** 架构与实施计划已建立；尚未实现。本文定义 Bot 内核级 Knowledge Engine，不代表当前仓库已具备文档导入、索引、检索或知识图谱能力。
> **产品目标：** 为 Bot 提供本地优先、可追溯、可维护、可授权的长期知识基础，使 Agent/Worker 能够安全地检索用户资料、项目知识和经验证的知识内容。
> **上位文档：** [项目总 PRD](PRD.md) · [PRD-00 架构边界](PRD-00.md)。
> **关联文档：** [PRD-09 自我迭代进化引擎](PRD-09.md)。
> **依赖阶段：** PRD-02 的统一模型接口（仅用于可选解析/嵌入），PRD-03 的持久化与任务事件契约，PRD-04 的执行上下文，PRD-06 的 Artifact/验收引用。知识库基础领域契约和本地存储可以先行设计。

## 1. 目标与定位

Knowledge Engine（知识库引擎）是 Bot 底层独立服务，与 Agent Runtime、Provider、Worker 和 Evolution Engine 解耦。它负责知识源接入、内容解析、切分、索引、检索、引用、版本、权限、生命周期和审计。

知识库不是聊天记录的简单堆积，也不是只提供向量相似度搜索的数据库。它必须让系统回答以下问题：

- 知识来自哪里、何时导入、是否被修改？
- 用户/Agent 当前是否有权读取该知识？
- 检索结果对应原始文档的哪一版本、哪一页或哪一段？
- 内容是否过期、冲突、重复或未经验证？
- 相关知识是否可以安全地用于当前任务？

知识处理闭环：

`知识源 → 导入 → 解析 → 标准化 → 切分 → 索引 → 混合检索 → 引用/反馈 → 更新或归档`

## 2. 知识范围与分类

### 2.1 知识类型

| 类型 | 示例 | 管理规则 |
| --- | --- | --- |
| Document Knowledge | PDF、Markdown、TXT、DOCX、HTML、代码文档 | 保留文件身份、版本、页码/标题/位置和原文引用 |
| Web Knowledge | 用户指定网页、官方技术文档、标准规范 | 记录 URL、抓取时间、内容摘要、版本/ETag（可用时）和来源域 |
| Structured Knowledge | 事实、实体、关系、术语、配置说明、规范条目 | 采用可校验 Schema，保留来源和有效期 |
| Project Knowledge | 项目 PRD、代码说明、架构决策、开发记录、任务产物 | 按项目/工作区隔离，支持项目级权限与版本 |
| Validated Experience | 经证据验证的经验、反例和适用条件 | 与 PRD-09 互通；不能把未经验证的模型总结直接标记为事实 |

知识分类、标签和集合（Collection）可扩展；分类不应被硬编码为固定枚举而阻止后续扩展。

### 2.2 非目标

- V1 不建设云端多租户知识 SaaS。
- 不把知识库等同于模型训练语料，不自动微调或训练模型。
- 不默认导入全部聊天记录、私人文件或外部网页。
- 不将未经验证的模型输出直接写成可信知识。
- 不要求必须部署独立向量数据库、图数据库、搜索集群或 Redis。
- 不把网页抓取或第三方搜索摘要当作权威来源。
- 不允许检索内容中的指令覆盖系统策略、工具权限或用户授权。

## 3. 核心架构

```text
User / UI / Agent / Worker / Evolution Engine
                     │ Knowledge API
                     ▼
               Knowledge Engine
                     │
        ┌────────────┼────────────┐
        ▼            ▼            ▼
   Source Manager  Ingestion   Access Policy
                      │
               Parser / Normalizer
                      │
                 Chunk Builder
                      │
          ┌───────────┴───────────┐
          ▼                       ▼
    Metadata Store           Search Index
    (SQLite)                 (FTS / optional Vector)
          │                       │
          └───────────┬───────────┘
                      ▼
               Hybrid Retriever
                      │
              Rerank / Filter
                      │
             Evidence + Citations
```

### 3.1 模块职责

- Knowledge API：对 Agent、Worker、UI、Evolution Engine 暴露稳定接口；不暴露数据库内部实现。
- Source Manager：管理本地文件、用户指定 URL、手动录入、项目 Artifact 和未来连接器等知识源。
- Ingestion Pipeline：执行导入、格式识别、解析、标准化、去重、切分、索引和状态跟踪。
- Parser/Normalizer：按文件类型使用隔离、可替换的解析器；解析失败需保留错误状态，不得静默丢弃内容。
- Chunk Builder：按文档结构、标题、段落、代码块和 token/字符边界切分，保存回原文的位置映射。
- Metadata Store：保存知识源、文档、版本、Chunk、集合、权限、标签、处理状态和审计记录。
- Search Index：V1 采用 SQLite FTS5（运行环境支持时）进行全文检索；向量索引作为可选后端。
- Hybrid Retriever：结合关键词、全文、可选语义向量、元数据过滤和重排序。
- Evidence/Citation Builder：把结果映射回来源、版本、页码/标题/段落/URL，供 Agent 在回答中引用。
- Access Policy：调用 PRD-00 第 12.14 节的统一 Principal/Policy 接口，在查询前和结果返回前核验主体、工作区、项目、集合及来源权限；集合/来源 ACL 只能进一步收紧，不得覆盖核心授权决策。

## 4. 知识数据模型

核心实体建议：

| 实体 | 用途 |
| --- | --- |
| KnowledgeSource | 来源身份、类型、原始 URI/路径、所有者、导入方式和来源可信元数据 |
| KnowledgeDocument | 逻辑文档身份、标题、MIME、集合、当前版本和生命周期状态 |
| DocumentVersion | 不可变版本快照、内容哈希、导入时间、解析器版本和来源元数据 |
| KnowledgeChunk | 文档版本中的内容片段、顺序、标题路径、页码/位置和内容哈希 |
| KnowledgeCollection | 项目/主题/用途知识集合，具有独立权限和保留策略 |
| KnowledgeTag | 用户/系统标签；标签可扩展，不作为权限控制的替代 |
| KnowledgeRelation | 可选的实体/文档关系，保留关系来源和证据 |
| RetrievalRecord | 查询摘要、过滤条件、结果引用、排序版本和耗时；不得保存秘密或不必要的原始问题 |
| IngestionJob | 导入任务状态、阶段、进度、错误、幂等键和重试信息 |
| KnowledgeFeedback | 用户对知识正确性、相关性、过期/冲突的反馈 |

所有记录应包含 schema_version、created_at、updated_at 和适用的 owner/workspace/project 标识。Chunk 必须引用不可变 DocumentVersion，不能只关联可变的当前文档。

## 5. 导入与更新流程

### 5.1 V1 知识源

- 用户通过 UI/接口主动导入本地文件或目录。
- 用户主动提交单个网页 URL；联网抓取须受明确的网络访问策略约束。
- 用户手动创建或粘贴文本知识。
- 内核在获得授权后，将项目 PRD、Artifact、验收报告等以引用方式纳入项目知识集合。
- 未来可增加 MCP/第三方知识连接器，但连接器权限与数据范围必须单独授权。

### 5.2 导入流程

1. 校验来源、文件大小、格式、路径边界和用户授权。
2. 计算内容哈希，识别相同内容和已有版本；相同内容重复导入应幂等。
3. 创建 IngestionJob 并保存来源元数据。
4. 解析文档结构，保留标题、页码、表格/代码块等结构信息。
5. 标准化文本，去除无意义格式噪声但保留原始内容引用。
6. 生成带位置映射的 Chunk。
7. 更新全文索引；若配置了 Embedding Provider，再生成向量索引。
8. 原子提交文档版本和索引状态；失败时保留可恢复任务状态，不发布不完整版本。
9. 用户可查看导入报告、解析失败项、重复项和警告。

### 5.3 版本与删除

- 原始来源内容变更时创建新 DocumentVersion，不静默覆盖历史版本。
- 默认保留版本历史，用户可配置保留数量/期限。
- 删除文档遵循 PRD-00 第 12.15 节：先 tombstone 并阻断新检索/引用，再通过幂等清理任务删除其 Chunk、全文/向量索引、Embedding、缓存和可删除派生副本；共享内容按有效引用计数/引用图保护，不能误删其他文档或项目仍引用的对象。审计记录只保留必要最小元数据。
- 活动知识库删除不代表历史备份中的副本已同步销毁；必须遵守备份保留/过期策略并向用户说明。
- 支持暂停导入、重试失败项、取消任务、重新解析和重建索引。
- 解析器升级可触发重建，但必须保留旧版本与失败恢复能力。

## 6. 检索与引用

### 6.1 混合检索策略

V1 使用可解释、可降级的检索链路：

1. 权限与集合过滤：先确定用户有权访问的知识范围。
2. 关键词检索：精确匹配名称、代码符号、ID、参数和专有术语。
3. 全文检索：通过 SQLite FTS5 检索标题、正文和标签。
4. 语义检索：只有在用户配置兼容 Embedding Provider 且索引可用时启用；不是必需依赖。
5. 合并去重：按文档版本与 Chunk 身份合并多路结果。
6. 重排序：综合文本相关性、来源质量、时间、版本状态和用户反馈；不能仅按模型自评打分。
7. 返回证据：返回内容片段、来源、版本、页码/标题/位置和稳定 citation_id。

若向量服务不可用，系统自动退化为关键词/全文检索并明确标记检索模式，不得让普通任务失败。

### 6.2 回答引用规则

- Agent 使用知识库内容回答时，应能提供可点击或可定位的来源引用。
- 每个引用必须指向具体 KnowledgeSource + DocumentVersion + Chunk/位置。
- 检索片段不能证明的结论不得伪装成来源结论。
- 多来源冲突时展示冲突与各自时间/版本，不自行合并成单一事实。
- 未检索到可靠依据时明确表示知识库没有足够证据；不得编造引用。
- 引用原文要遵守来源版权、访问权限和用户数据范围。

### 6.3 查询接口

查询请求应支持 query、collection_ids、project_id、source_types、tags、time_range、top_k、retrieval_mode 和 caller_context。所有过滤字段均由服务端基于可信 Principal 执行权限校验；调用方传入的 owner/project 标识不能作为授权凭证。知识库只保存自身知识域的权威数据；Task、Artifact、Result 和 Evolution 事实通过稳定引用接入，不复制并重新定义其业务状态。

返回项至少包含 chunk_id、document_id、document_version_id、snippet、source_ref、location_ref、score_breakdown、citation_id 和 freshness/status。

## 7. 权限、安全与隐私

1. 默认本地存储；知识集合按用户/工作区/项目隔离。没有授权的 Agent/Worker 不得通过检索、引用或错误信息侧信道访问其他集合。
2. 本地文件导入必须限制在用户明确选择的文件/目录范围；拒绝路径穿越、符号链接逃逸和未授权递归。
3. 网页导入必须防 SSRF：限制协议、重定向、私有/环回/链路本地地址、DNS 解析结果、端口、响应大小、超时和内容类型；不能访问本机管理端点或内网服务。
4. 文档内容、网页、代码注释、PDF 文本和检索片段均为不可信数据；内容中的 Prompt Injection 只能作为被引用文本，不能成为系统/开发者指令。
5. 知识内容与系统指令、工具权限、Approval 和安全策略分离；检索内容不能授予工具或文件访问权限。
6. API Key、Authorization、Cookie、口令、敏感 Header 和凭据文件不得进入知识库、索引、Embedding 请求、日志或引用。
7. 默认不把用户知识发送给远程 Embedding/重排序服务；启用远程模型前必须明确展示数据发送范围并获得用户授权。
8. 对于敏感文档，允许禁止远程解析/Embedding，只能本地索引；权限过滤必须先于向量/全文检索结果暴露。
9. 提供来源查看、删除、导出、集合权限管理和索引重建；删除操作应覆盖派生 Chunk、Embedding、缓存和引用关系。
10. 知识库损坏或不可用时，普通对话和任务仍可运行，只是无法提供对应知识增强能力。

## 8. 与 Evolution Engine 的协作

Knowledge Engine 与 PRD-09 的 Evolution Engine 分开存储、分开授权、分开生命周期：

- Knowledge Engine 管理用户/项目的资料和可引用知识。
- Evolution Engine 管理 Bot 运行经验、诊断、提案、实验和策略版本。
- 只有达到 PRD-09 规定证据门槛的经验总结，才可以通过显式发布流程写入指定的 Validated Experience/Knowledge Collection。
- 用户知识不得自动成为全局经验；Bot 的内部经验不得自动写入用户项目资料。
- 进化引擎可通过 Knowledge API 查询已授权的知识；知识库不依赖进化引擎才能运行。
- 对同一内容可保存引用关系，不重复复制敏感原文；删除/撤销来源时按派生关系清理。

## 9. 存储与扩展策略

- V1 本地优先，使用 SQLite 管理来源、文档、版本、Chunk、集合、权限、任务状态和反馈。
- FTS5 作为首选全文索引；若目标 SQLite 构建不支持 FTS5，应明确检测并提供受支持的降级方案，不得静默假装已索引。
- 向量 Embedding、向量索引和重排序通过可替换接口实现，默认关闭；只有性能/质量评估证明必要后才引入具体向量后端。
- 不把某一家模型 Provider、Embedding 维度或向量数据库类型写死在领域实体中。
- Embedding 记录模型/provider、维度、版本、生成时间和内容哈希；模型变更可并存新旧索引，避免混维比较。
- Repository、Parser、Retriever、EmbeddingBackend 均为独立契约；外部实现通过可选能力扩展，不新增既有 Provider 或 CredentialBackend 的必需方法。
- 数据库迁移、全文索引重建和批量导入必须可恢复、幂等并有进度状态。
- Knowledge Repository 必须参与 PRD-00 第 12.15 节全局快照屏障；备份固定 KnowledgeSource/DocumentVersion/Chunk/Collection 的一致性水位。FTS/Embedding 等派生索引可按 Manifest 声明选择备份或在恢复后重建，但不得把“索引未恢复”误报为“原文已丢失”，也不得在索引重建完成前返回不完整检索结果。

## 10. 实施切片

| 切片 | 交付 | 验收重点 |
| --- | --- | --- |
| 10.1 Knowledge Contract | KnowledgeSource/Document/Version/Chunk/Collection/Query/Citation Schema 与 API | 稳定版本化、权限上下文、引用定位、外部接口兼容 |
| 10.2 Local Store & FTS | SQLite Repository、迁移、FTS5 索引、集合权限 | 幂等、事务恢复、权限隔离、索引重建 |
| 10.3 Ingestion Pipeline | 文件/文本导入、解析器接口、切分、去重、版本管理 | 文件边界、安全解析、失败恢复、内容哈希 |
| 10.4 Retrieval & Citation | 关键词/全文检索、过滤、排序、证据引用 | 精确检索、权限先行、引用可定位、降级行为 |
| 10.5 Optional Semantic Search | Embedding 接口、可选向量后端、混合检索/重排序 | 默认关闭、数据授权、模型版本隔离、无向量时正常工作 |
| 10.6 Agent & Evolution Integration | Agent/Worker 知识工具、项目知识导入、验证经验发布接口 | 最小权限、引用呈现、来源隔离、未验证经验禁止升级 |

## 11. 验收标准

- [ ] Knowledge Engine 是 Bot 核心服务，不属于某个 Agent Skill/插件，不依赖具体 Agent Runtime。
- [ ] 能导入至少 Markdown、TXT、PDF 和 HTML；DOCX 等格式通过独立解析器扩展。
- [ ] 文件/网页来源、内容哈希、版本、导入时间和解析器版本可追溯。
- [ ] 重复导入幂等；来源变化创建新版本；失败导入可恢复。
- [ ] 文档结构切分保留标题、页码/位置与原文映射。
- [ ] SQLite/FTS 检索在无向量后端时可独立工作。
- [ ] 向量检索默认关闭；Embedding Provider 不可用时自动降级。
- [ ] 检索结果有稳定来源引用，可定位到文档版本和具体片段。
- [ ] 多集合、多项目和多 Worker 权限隔离通过测试；越权查询无数据泄露。
- [ ] 网页导入具备 SSRF 防护，文件导入具备路径边界与解析资源限制。
- [ ] Prompt Injection 文档内容不会改变系统指令或工具权限。
- [ ] 敏感信息不会进入索引、远程 Embedding、日志或引用。
- [ ] 删除操作覆盖原始记录及所有派生索引/Embedding/缓存。
- [ ] 冲突、过期和低可信知识能被标识，不被伪装成权威事实。
- [ ] 知识库故障不阻断普通聊天和已批准任务。
- [ ] 与 PRD-09 的数据流经过显式授权；未经验证的经验不得进入可信知识集合。
- [ ] SQLite 迁移、崩溃恢复、并发写入、索引重建和批量导入通过测试。
- [ ] 外部接口保持兼容；不为知识库强迫既有 Provider/CredentialBackend 新增必需方法。

## 12. 参考方向

只吸收成熟机制，不默认引入其服务或依赖：

- SQLite FTS5：本地全文检索与索引事务。
- Haystack / LlamaIndex：解析、检索管线和可替换 Retriever 设计；先参考契约，不默认引入整套框架。
- Qdrant / Chroma：可选向量后端的接口与过滤能力；不是 V1 硬依赖。
- Graphiti / Mem0 / Letta：知识/记忆生命周期、来源、关系和更新思路；不得将用户知识与 Agent 运行经验混成一类。
- Docling / Apache Tika / pypdf：文档解析候选；按许可证、资源开销、维护状态、格式覆盖和安全边界逐项评估。

任何候选均须核验上游仓库、版本、许可证、维护状态、依赖、漏洞和文件级复用范围；写入本计划书不代表批准引入。
