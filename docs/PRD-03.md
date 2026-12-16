# PRD-03：TaskPackage、任务状态机与人工审查

> **文档定位：** V1 任务领域模型、持久化、人工审批和恢复机制专项计划。  
> **状态：** 计划已细化；待开发。  
> **上位需求：** [项目总 PRD](PRD.md) · [产品基础与架构边界](PRD-00.md)。  
> **参考研究：** [开源项目调研与复用决策](OPEN_SOURCE_RESEARCH.md) 第 10 节 Agent Autoloop，以及 PydanticAI Deferred Tools、Cayu、LangGraph 等候选。  
> **前置阶段：** PRD-02 统一模型调用接口可用；PRD-02 的凭据安全验收不得被本阶段绕过。

本文件定义 PRD-03 的计划和验收标准，不代表功能已实现。实现前仍须审查当前代码、依赖和 SQLite 存储边界。

## 1. 阶段目标

建立可持久化、可审查、可恢复的任务生命周期，使主 Agent 能将用户目标整理为结构化 TaskPackage，由用户审查具体执行内容；只有当前版本获得有效批准后，任务才可进入后续 Worker 分发。

本阶段同时建立长期 Task 与短执行轮次 Run 的分离模型，以及版本化事件记录，为 PRD-04 的有限执行轮次、暂停和恢复提供可靠事实来源。

## 2. 范围与非目标

### 2.1 本阶段交付

- TaskPackage、不可变 TaskPackageVersion 和内容摘要。
- ReviewDecision 与可执行 Approval 授权记录。
- Task、TaskRun、RunAttempt、TaskStep 的领域模型及 SQLite 持久化。
- 会话与任务关联、消息顺序和恢复所需的最小会话记录。
- 任务状态机、审批状态机、事件记录和幂等约束。
- 等待澄清、等待审批、暂停、恢复、取消及终态表达。
- 内部版本化 Event Envelope；先支持本地用户操作和内部系统事件。
- 执行端可调用的审批校验接口；PRD-04 必须使用该接口，不得自行判断批准状态。

### 2.2 明确不做

- Worker 实际执行、并发调度或子进程隔离（分别归 PRD-04、PRD-04.5）。
- 外部 IM、Webhook、邮件、第三方卡片通知或远程事件总线。
- 通用 Cron/定时任务平台、后台自治循环或分布式队列。
- 自动批准、自动扩大权限或仅依赖 Prompt 的安全控制。
- Postgres、Redis、Temporal、LangGraph 等独立工作流运行时；V1 先采用 SQLite 和自有状态机。
- 长期向量记忆、知识图谱或跨用户多租户任务系统。

### 2.3 与 PRD-02 Agent ConversationStore 的职责边界

PRD-02 已实现独立的 Agent ConversationStore：负责保存 PydanticAI Conversation 消息历史、会话分支与 revision，并支持应用重启后继续对话。它不是 PRD-03 的 Task/Run/Event 数据库。

- PRD-03 不重复实现第二套 Agent 消息历史存储；Task/Run/Event 数据仍由本阶段定义的领域 schema 和事务管理。
- 本阶段负责定义 Conversation 与 Task/TaskRun 的关联元数据、关联建立/解除规则，以及恢复时如何确定有效的 conversation_id。
- 关联元数据必须由 Bot 的应用层协调维护，不能把 PydanticAI SDK 的 Conversation 对象直接当作 Task 领域记录。
- 当前 PRD-02 ConversationStore 与 Task 数据尚无跨领域原子事务。实现前必须选择可验证的一致性策略（例如同一 SQLite 数据库事务边界，或带 outbox/修复扫描的可恢复双写）；在决策和故障注入验收完成前，不得宣称任务与会话历史原子一致。
- Task 终态、Attempt 终态或 Conversation 写入失败时，必须明确记录可恢复状态；不得静默丢弃消息，也不得自动重放工具副作用。

## 3. 核心领域对象

| 对象 | 责任与最低字段 |
| --- | --- |
| Task | 稳定 task_id、创建来源、当前状态、当前版本号、创建/更新时间 |
| TaskPackageVersion | 不可变版本号、规范化内容、content_digest、schema_version、创建时间 |
| TaskStep | 稳定 step_id、顺序、目标、输入/输出约束、依赖、状态和验收条件 |
| ReviewDecision | decision_id、被审查版本/摘要、批准或驳回、操作者、时间、备注 |
| Approval | approval_id、版本/动作摘要、策略版本、操作者、签发/过期时间、nonce 使用状态 |
| TaskRun | run_id、task_id、执行版本、触发原因、状态和创建时间 |
| RunAttempt | attempt_id、run_id、序号、输入检查点、开始/结束时间、回执、错误分类 |
| TaskEvent | event_id、schema_version、task_id、run_id（可空）、事件类型、来源、时间、payload 摘要 |
| Conversation | 复用 PRD-02 ConversationStore 的 conversation_id、模型/Profile 引用、创建/更新时间及关联任务；本表只定义任务域关联元数据，不复制消息正文 |
| ConversationMessage | message_id、conversation_id、顺序、角色、内容引用/内容、时间及关联 task/run |

字段细节、索引和迁移方式应在实现前以 ADR 或数据模型说明固定；不得把 Agent SDK 对象直接序列化为数据库领域结构。

## 4. 状态机

### 4.1 Task 状态

建议状态：

- DRAFT：草拟中。
- PENDING_REVIEW：等待用户审查。
- APPROVED：当前版本已获得有效批准。
- READY：满足分派前置条件。
- RUNNING：存在活动执行轮次。
- WAITING_INPUT：等待用户补充信息。
- WAITING_APPROVAL：等待某项具体高风险动作的额外批准。
- PAUSED：用户或系统明确暂停。
- COMPLETED：达到任务验收条件。
- REJECTED：当前提交被驳回。
- FAILED：不可继续的失败。
- CANCELLED：已取消。

允许的迁移必须集中定义并测试。禁止通过任意字段赋值绕过状态机。驳回后修改内容应创建新版本并重新进入审查；不得将旧批准自动迁移到新版本。

### 4.2 Approval 状态

至少区分 PENDING、APPROVED、REJECTED、EXPIRED、REVOKED、CONSUMED。批准记录与授权凭据应分离：ReviewDecision 记录用户做过什么决定；Approval 表示某一具体版本/动作在有效范围内可被执行端消费的授权。

批准必须精确绑定：
- 本地操作者身份/可信交互主体；
- TaskPackageVersion ID 与规范化内容摘要；
- 需要授权的动作摘要及目标资源范围；
- 策略版本；
- 签发时间、过期时间和一次性 nonce。

执行端必须重新校验以上字段和当前策略。内容、参数、目标、权限范围或策略发生影响授权的变化时，旧 Approval 失效。一次性授权被消费后不可重放。不得仅凭客户端传入的 approved=true 或可猜测 URL 授权。

V1 没有服务端多用户账号体系；操作者身份按本机受信任应用会话中的 `local_user Principal` 建模。本地进程/IPC 必须验证调用方，不得把任意本机客户端自动视为可信用户。Principal 类型、签发/撤销和统一 PolicyDecision 契约以 [PRD-00 第 12.14 节](PRD-00.md) 为准；本阶段负责定义 V1 本地用户身份、Task 级 Policy/Approval 和执行端校验接口。

### 4.3 Run 与 Attempt 状态

Task 表示长期事项；TaskRun 表示一次执行目标；RunAttempt 表示一次有边界的 Agent 执行轮次。单次轮次结束不代表 Task 完成。

Run/Attempt 至少覆盖 QUEUED、RUNNING、WAITING_INPUT、WAITING_APPROVAL、PAUSED、SUCCEEDED、FAILED、CANCELLED、INTERRUPTED、OUTCOME_UNKNOWN。实际状态应避免重复表达同一事实，并在实现前确定唯一迁移表。

等待期间必须先持久化任务状态、检查点和回执，再结束活动执行轮次。恢复时创建新的 RunAttempt，不复用已结束的 Attempt。

## 5. 事件契约与恢复

### 5.1 Event Envelope

每个事件至少包含：
- event_id：稳定且唯一；
- schema_version：事件结构版本；
- task_id：所属任务；
- run_id：关联执行轮次，可为空；
- event_type：受控枚举；
- source：本地用户操作或内部组件；
- principal_id：由内核认证的发起主体；系统恢复/迁移事件使用明确的 system_service Principal；
- policy_decision_id：适用时关联本次授权决策；不得把客户端传入值当作决策证明；
- occurred_at_utc：UTC 事件发生时间；
- sequence：任务内单调递增序号；
- payload：经过 Schema 校验的最小业务数据；
- correlation_id / causation_id：可选关联链。

事件正文、Webhook/Issue/网页内容或 Agent 回执均是不可信输入，不得决定 Agent、工作目录、命令、权限、策略或审批结果。

### 5.2 事件与状态一致性

- 状态变更和对应事件应在同一 SQLite 事务中写入，或采用可恢复的事务性记录方案。
- event_id 和幂等键必须有唯一约束；重复事件不得重复产生审批或执行。
- 事件只追加，不覆盖历史；更正通过新事件表达。
- sequence/cursor 可用于读取增量事件；客户端断线不改变任务状态。
- schema 升级必须有兼容策略；未知事件类型不得被静默解释为成功。
- 进程在外部副作用发生后、结果确认前崩溃时，记录 OUTCOME_UNKNOWN，进入人工核验，不得假设未发生并自动重放。

### 5.3 人工输入与恢复

用户补充信息、批准、驳回、暂停、继续和取消均作为可追踪事件记录。恢复流程必须核验任务当前版本、当前状态、关联审批、检查点和幂等键。旧会话/旧卡片/重复回答不得再次触发已消费操作。

PRD-03 只定义本地事件与恢复契约；通知通道和外部事件源后置，归 PRD-05 或后续专项。

## 6. SQLite 持久化与数据管理

- SQLite 为 V1 任务事实的唯一主存储；连接、事务、外键、索引、迁移和并发访问策略需明确。
- 任务版本、审查记录、审批记录和事件历史不得因更新当前任务而丢失。
- 关键状态迁移应具备事务边界；写入失败时不得留下“已批准但无对应版本”或“已分派但无事件记录”的静默不一致。
- 为 task_id、version、event_id、sequence、approval nonce 和幂等键建立唯一/查询约束。
- 数据库损坏、磁盘空间不足、迁移失败、备份恢复和重复导入必须有确定行为。
- Task Repository 必须参与 PRD-00 第 12.15 节全局快照屏障，导出一致性 SQLite 快照及对应事件 cursor；恢复后验证 Task/Run/Attempt/Approval/TaskEvent 的外键、状态迁移和事件序列，不得恢复出“已批准但版本不存在”或“已完成但执行事实缺失”的任务。
- 删除任务必须遵循 PRD-00 第 12.15 节：先写入 tombstone 并立即阻止新的执行/读取，再通过幂等清理任务处理会话、事件可删除载荷、Artifact 引用和派生数据。必须区分软删除、永久删除、审计最小元数据保留和历史备份残留；不得因删除一个任务误删被其他任务引用的共享 Artifact，也不得声称删除了外部服务副作用。
- 凭据仍由 PRD-02 CredentialBackend 管理；PRD-03 不复制或明文存储 API Key。

## 7. 安全边界

1. Policy、Approval 和 Executor 是独立控制环节；审批不等于沙箱，Prompt 规则不等于授权。所有模块共用 PRD-00 定义的 Principal/PolicyDecision 契约，不得各自实现冲突的授权规则。
2. 只有内核校验通过的当前版本 Approval 才能授权后续执行。
3. 外部消息、模型输出、工具描述、Skill 和 Agent 回执均按不可信输入处理。
4. 任务内容不能自行扩大工具白名单、文件范围、网络权限或执行器选择。
5. Approval 的 nonce 必须高熵、短时效、单用途、不可重放并可撤销；敏感动作还需在执行时重新检查策略。
6. 日志仅记录必要元数据和安全摘要，不记录凭据、敏感 Header 或不必要的完整私密内容。

## 8. 实施切片

| 切片 | 内容 | 退出条件 |
| --- | --- | --- |
| 03.1 领域模型与状态迁移 | Task、TaskPackageVersion、Step、ReviewDecision、Approval、Run、Attempt、事件模型 | 状态迁移表确定；非法迁移和版本变更测试通过 |
| 03.2 SQLite Repository | schema、事务、索引、迁移、恢复 | 重启、损坏、磁盘错误、重复写入和事务失败行为可验证 |
| 03.3 审查与授权 | 审查 API、摘要、nonce、过期/撤销/消费 | 版本/摘要/身份/有效期不匹配、重放和未批准执行均被拒绝 |
| 03.4 会话与事件恢复 | 会话记录、Event Envelope、等待输入/审批、暂停/恢复 | 事件顺序、去重、cursor、重启恢复和未知副作用测试通过 |
| 03.5 集成与审查 | Agent 输出 TaskPackage 草案，用户审查后形成持久记录 | 无真实 API Key 测试通过；端到端审查闭环可复现；安全审查无阻断项 |

## 9. 验收标准

- [ ] TaskPackage 版本不可变；修改执行内容会生成新版本和新摘要。
- [ ] ReviewDecision 明确记录批准/驳回的确切版本、摘要、操作者和时间。
- [ ] Approval 绑定版本、动作、资源范围、策略版本、有效期和一次性 nonce。
- [ ] 未批准、已过期、已撤销、已消费、摘要不匹配或版本过期的授权均被执行端拒绝。
- [ ] 非法状态迁移被拒绝；状态和事件不会静默分叉。
- [ ] Task、Run 和 Attempt 分离；每轮有界且有明确终态/回执。
- [ ] 等待人工输入/审批时先持久化再结束当前轮次；恢复创建新的 Attempt。
- [ ] 重复事件、重复回答和重复请求不会重复消费授权或触发副作用。
- [ ] 进程重启后可恢复任务状态、事件 cursor、审批历史和最近检查点。
- [ ] 外部副作用结果未知时标记 OUTCOME_UNKNOWN，不自动重放。
- [ ] SQLite 迁移、损坏、磁盘空间不足、备份恢复和删除语义有测试/说明。
- [ ] 日志、异常、数据库和测试快照不泄露凭据。
- [ ] 核心测试不需要真实 Provider Key 或真实模型服务。
- [ ] 文档、代码、Schema 与测试一致；CI 实际运行通过。
- [ ] 最终代码审查无阻断级问题。

全部满足且自检、审查和 CI 通过后，PRD-03 才可标记完成。

## 10. 开源参考的采用边界

- Agent Autoloop：参考事件驱动、短执行轮次、等待时释放活动资源、人工回答触发恢复；不引入其 Node Runtime、规则格式、插件 API 或数据库模型。
- PydanticAI Deferred Tools：可参考工具级暂停/恢复；不能替代 TaskPackage 级审批、持久化授权和执行端 Policy。
- Cayu、LangGraph 等：只对照长任务恢复、状态迁移和检查点设计；V1 不引入第二套 Agent Runtime 或工作流平台。
- 任何代码/依赖复用均须固定版本/commit，检查 LICENSE、NOTICE、传递依赖、安全与退出方案；本计划不代表已复制代码或增加依赖。

## 11. 执行规则

按项目既定流程执行：`main` 是正式主线，`testing` 是长期测试专用分支；测试验证在 `testing` 进行，验收后再更新 `main`。不得擅自创建、删除或改名分支。每次 Git 写入前合并执行自检与项目审查；不得把计划文档更新误报为功能实现。

## 12. 事务化事件与 Outbox 补充要求（T3 Code 参考，2026-12-08）

为避免任务状态与外部副作用之间出现双写不一致，PRD-03 的持久化设计补充以下要求：

1. 命令决策只读取当前持久状态并生成领域事件/拒绝结果；不得在状态机决策或 SQLite 事务中调用模型、网络、文件、进程或 Git。
2. Task/Approval/Run 状态投影、Event、Command Receipt 和 Outbox Intent 在同一事务提交。事务失败时四者均不可部分成功。
3. Outbox Worker 在事务提交后执行外部副作用；完成/失败/结果未知通过新命令写回，不在原事务中等待网络或进程。
4. 命令返回的 accepted/committed 只表示意图持久化，不等于外部动作已完成。API/UI 必须区分 queued、running、succeeded、failed、outcome_unknown。
5. Outbox 任务必须具有稳定幂等键、目标资源、任务版本、审批引用、过期时间和重试上限；执行前再次验证审批、策略和资源状态。
6. 事件订阅必须按 Principal/资源权限过滤，并处理断线重连、cursor、背压、重复投递和事件 Schema 版本。
7. 若事件日志采用有限保留，必须定义投影快照、审计保留和升级解码策略；不能假设仅凭有限事件日志可重建全部历史。

验收补充：
- [ ] 故障注入覆盖事务提交前崩溃、提交后 Outbox 未消费、重复消费、消费中崩溃和结果未知。
- [ ] 数据库中不存在已确认任务状态但无对应 Outbox Intent 的不一致状态。
- [ ] 外部副作用完成前，API/UI 不显示最终成功。
- [ ] 重连后客户端按 cursor 获取权限范围内的缺失事件，不丢失或越权补发。
