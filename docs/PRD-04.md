# PRD-04：同进程串行 Worker 执行与恢复

> **定位：** V1 Worker 契约、串行分派、有限执行轮次、暂停/恢复和结果回传计划。  
> **状态：** 计划已细化；待开发。  
> **前置：** PRD-03 的 TaskPackage 版本、审批授权、持久化状态机和事件契约通过验收。  
> **后续：** PRD-04.5 才增加 Worker 子进程与操作系统级隔离。

本文件是实施计划，不代表 Worker 已实现。PRD-04 明确保持同进程、串行执行；不得将本阶段描述成 OS 级沙箱或子进程隔离。

## 1. 阶段目标

将已批准的 TaskPackage 交给受控 Worker 执行，并可靠记录步骤、执行轮次、状态、结果、错误和证据。执行必须有界；需要用户补充信息或审批时，保存回执并结束当前执行轮次，待用户事件到达后创建新轮次恢复。

核心原则：长期 Task 持续存在，单次 RunAttempt 短而有界；等待期间不保留持续运行的 Agent 循环，也不持续消耗模型 Token。

## 2. 范围与非目标

### 2.1 本阶段交付

- Worker、WorkerAssignment、Dispatcher、RunAttempt 和执行结果契约。
- 同进程、串行 Worker 调用与状态管理。
- 执行前审批/策略二次校验。
- 步骤状态、检查点、幂等键和回执持久化。
- 有界执行轮次、暂停/等待、恢复、取消和终态。
- 结果、错误、Artifact 引用和可验证证据回传；Artifact 通过 PRD-06 暂存/提交接口进入权威存储。
- 超时、取消、异常、进程中断和未知副作用处理。
- Mock Worker、Mock Agent/Tool 和离线测试。

### 2.2 明确不做

- 操作系统子进程、容器、microVM 或其他强隔离（归 PRD-04.5）。
- Worker 并发、Worker 之间直接通信或内部群聊（归 PRD-05）。
- 自动重试模型生成、工具副作用或交付操作。
- 分布式队列、远程 Worker、云端调度和通用工作流引擎。
- 默认允许任意 Shell、任意文件系统、任意网络或继承全部宿主环境变量。
- 仅凭 Agent 自述判定成功。

## 3. 关键架构与边界

### 3.1 执行流程

已批准 TaskPackageVersion → Dispatcher 复核 Approval/Policy/digest → 同进程串行 Worker → 创建 RunAttempt → 执行受限步骤 → 保存检查点/事件/回执 → 返回结果、等待、失败或未知状态 → 持久化 Task/Run 状态。

PRD-04 的“执行上下文隔离”是领域状态、会话上下文、工具清单和数据引用隔离，不等同于操作系统安全边界。同一进程内的恶意 Python 插件或任意代码不能被本阶段可靠隔离，因此不可信 Native Plugin 不得在此阶段直接加载执行。

### 3.2 有界轮次，不提前引入子进程

- 每次 RunAttempt 必须有最大步骤数、最大模型/工具调用次数或明确预算/截止条件。
- 到达边界时返回结构化回执和明确状态，不能无限循环。
- 等待用户输入/审批时，先持久化检查点、待回答问题、审批请求和事件，再结束当前轮次并释放活动执行资源。
- 恢复时创建新的 RunAttempt，从最后一个已确认检查点继续；不恢复内存中的旧 Agent 对象。
- PRD-04 可结束当前 async task/coroutine 或 Agent turn；不要求创建或退出 OS 子进程。进程生命周期和系统权限隔离只在 PRD-04.5 设计。
- 宿主进程意外退出时，使用 PRD-03/04 的持久化事实恢复；执行过但结果未确认的外部副作用必须标记 OUTCOME_UNKNOWN。

## 4. Worker 与分派契约

### 4.1 Worker 输入

至少包括 task_id、TaskPackageVersion ID/摘要、run_id、attempt_id、worker_id、已验证步骤输入、前序结果引用、允许使用的工具标识及参数 Schema、受限工作区/资源策略引用、取消信号、截止时间、预算和 trace/correlation ID。

不得将客户端传入的 approved 布尔值作为授权凭证。Worker 只接收内核签发的 worker Principal 和范围受限的 Capability Grant；授权上下文引用必须关联统一 PolicyDecision、TaskPackageVersion、Approval（如需要）及动作摘要。执行敏感动作前再次请求统一 Policy/Approval 校验，不接受调用方自报身份或 approved 标记。

### 4.2 Worker 输出

结构化返回至少包括：
- 状态：SUCCEEDED、WAITING_INPUT、WAITING_APPROVAL、FAILED、CANCELLED、INTERRUPTED 或 OUTCOME_UNKNOWN；
- 已完成/未完成步骤及检查点；
- 结果摘要、Artifact 引用和证据；
- 错误类别、稳定错误码和安全摘要；
- 已执行动作记录与副作用确认状态；
- RunAttempt 开始/结束时间和实际可获得的消耗统计。

不允许仅返回一段自然语言并由上层猜测状态。

### 4.3 Dispatcher 规则

- 串行分派；同一任务/步骤的重复请求由幂等键去重。
- 分派前核验 TaskPackage 当前版本、内容摘要、Approval 状态/有效期/nonce 和 Policy。
- 任务内容变更、审批撤销/过期或策略不再允许时拒绝分派。
- 不自动重试失败的模型请求或具有外部副作用的工具调用。
- 纯计算步骤的重试也必须由显式、可测试的幂等策略允许；V1 默认不自动重试。
- Worker 失败不自动降级模型、不切换 Provider、不静默跳过步骤。

## 5. 步骤、暂停与恢复

建议步骤状态至少包含 PENDING、READY、RUNNING、WAITING_INPUT、WAITING_APPROVAL、SUCCEEDED、FAILED、SKIPPED、CANCELLED、OUTCOME_UNKNOWN。具体迁移表在实现前固定。

步骤只有在输出和必需证据已持久化后才能标记 SUCCEEDED。跳过步骤必须有明确策略原因，不能用跳过掩盖失败。

暂停原因至少区分 WAITING_INPUT、WAITING_APPROVAL 和 PAUSED。恢复前必须验证：
1. TaskPackage 版本与摘要仍匹配；
2. 所需 Approval 未过期、未撤销、未消费且范围匹配；
3. 检查点完整且 Schema 版本可读；
4. 幂等键和步骤状态表明哪些动作已确认；
5. 不存在未处理的 OUTCOME_UNKNOWN 副作用。

用户回答和批准作为 PRD-03 的新事件写入。重复回答、旧任务卡片或过期请求不得再次触发执行。

## 6. 超时、取消和崩溃

- 区分连接/模型/工具超时；每个步骤和整个 RunAttempt 都有上限。
- 取消应向当前协程和工具调用传播并执行清理；取消不能伪装成成功。
- Worker 异常转为稳定错误类别；诊断日志不得包含凭据或敏感 Header。
- 宿主进程重启后，根据最后持久化状态恢复；无法确认外部副作用时标记 OUTCOME_UNKNOWN，交由人工核验。
- 不得因进程重启自动重放最后一个尚未确认的工具调用。

## 7. 安全执行基线

1. Policy 在执行端校验 Agent 身份、任务授权、工具、参数、目标资源和风险等级。
2. 工具使用显式白名单与参数 Schema；工具描述和模型输出均不可信。
3. 文件工具限制在任务工作区内，校验路径穿越、符号链接和竞态；不开放任意文件访问。
4. 网络工具按域名/目标策略限制；网页内容或 Agent 指令不能扩大网络范围。
5. 环境变量采用显式允许列表；不向 Agent/Worker 暴露全部宿主环境和凭据。
6. 限制输出大小、步骤数、调用次数、执行时间和可控资源；不足的 OS 级限制留给 PRD-04.5。
7. Prompt、Skill、Issue、Webhook、网页、MCP 工具说明和 Agent 回执均不能授予权限。
8. 高风险动作需经过审批；审批后执行端仍需再次检查 Policy。

## 8. 持久化与事件

- 每次 Assignment、RunAttempt、Step 状态变化和结果回执关联稳定 ID。
- 状态、检查点和事件遵循 PRD-03 的事务/幂等约束。
- 任务事件具有 schema_version、sequence/cursor 和稳定 event_id。
- 重复事件可去重；客户端断线不终止 Worker；恢复后可补拉事件。
- 结果和 Artifact 先经 PRD-06 暂存/校验/提交确认，再将步骤标记完成；引用必须可验证存在。
- 外部副作用记录 PREPARED、IN_PROGRESS、CONFIRMED、OUTCOME_UNKNOWN 等状态；数据库事务不能回滚外部系统操作。

## 9. 实施切片

| 切片 | 内容 | 退出条件 |
| --- | --- | --- |
| 04-A Worker 契约 | Worker 输入/输出、Assignment、RunAttempt、错误和结果类型 | 契约版本明确；Mock Worker 测试通过 |
| 04-B Dispatcher | 审批/Policy 复核、串行调度、幂等分派 | 未批准/过期/摘要不匹配/重复请求测试通过 |
| 04-C 有界执行 | 步骤运行、预算/截止条件、检查点和回执 | 不会无限循环；每个退出路径状态明确 |
| 04-D 暂停/恢复 | 等待输入/审批、保存状态、创建新 Attempt 恢复 | 重启、重复回答、审批失效和未知副作用测试通过 |
| 04-E 结果与错误 | Artifact 引用、证据、错误分类、取消/超时/崩溃 | 结果有来源；失败不伪装成功；不自动重放副作用 |
| 04-F 集成审查 | Agent Runtime、工具、存储和事件集成 | 端到端 Mock 流程通过；安全审查无阻断项 |

本文件内部实施切片统一使用 04-A 至 04-F，避免与独立阶段 PRD-04.5（Worker 子进程隔离）混淆。

## 10. 验收标准

- [ ] 只有审批有效且版本/摘要匹配的 TaskPackage 才能分派。
- [ ] Dispatcher 串行执行；重复分派按幂等键去重。
- [ ] Worker 输入输出为稳定结构化契约，不依赖厂商 SDK 对象。
- [ ] 单次 RunAttempt 有明确边界，不会无限执行。
- [ ] Task、Run 和 RunAttempt 分离；每轮有状态、回执、检查点和终态。
- [ ] 等待输入/审批时先持久化并结束当前轮次，不保留常驻 Agent 循环。
- [ ] 恢复创建新 Attempt，核验版本、审批、检查点、幂等键和副作用状态。
- [ ] 取消、超时、异常、进程中断和结果未知均有明确状态及测试。
- [ ] 未确认外部副作用标记 OUTCOME_UNKNOWN，不自动重放。
- [ ] 工具白名单、参数 Schema、工作区、网络和环境变量边界有测试。
- [ ] 不把同进程上下文隔离宣称为 OS 级安全隔离。
- [ ] 不引入 Worker 并发、外部群聊、远程队列或子进程执行。
- [ ] Artifact 引用可验证；结果有证据，不能仅凭 Agent 自述成功。
- [ ] 无真实 API Key 的 Mock/离线测试实际运行通过；CI 通过。
- [ ] 文档、实现、状态迁移和错误行为一致；最终审查无阻断级问题。

全部满足且自检、审查和 CI 通过后，PRD-04 才可标记完成。

## 11. 开源参考与采用决策

- Agent Autoloop：重点参考事件驱动、短轮次、等待时释放活动资源、人工回答触发恢复；不移植其 Node Runtime、插件 API、规则格式、卡片 Token 和数据库模型。
- PydanticAI：优先复用当前已选 Runtime；Deferred Tools 可作为暂停机制参考，但任务级审批和持久化恢复由 Bot 管理。
- Flower Shop Agents：参考窄职责 Worker、审批闸门和 Fake Model 测试；不因示例使用其他编排工具就引入新运行时。
- LangGraph、DBOS、Temporal、Hatchet、Restate：仅作状态/持久化工作流比较；V1 保持 SQLite 和自有状态机，除非后续 ADR 证明当前方案不足。
- 许可证、源码、依赖和安全必须按选定版本重新核验；本计划不表示复制代码或增加依赖。

## 12. 与 PRD-04.5 的明确分界

PRD-04 仅提供同进程串行执行与领域级上下文隔离。PRD-04.5 才评估并实现子进程启动/通信/取消、工作目录与文件系统隔离、系统身份、网络出口、环境变量与凭据注入、CPU/内存/进程数限制、崩溃回收、平台差异和沙箱威胁模型。

不得在 PRD-04 中以未来会增加沙箱为由默认执行不可信任意代码。

## 13. 执行规则

按项目既定流程执行：修改前检查 main 当前状态；完成自检与审查后才提交 main；提交后核对文件内容、提交和 CI。不得自行创建分支；不得把计划文档更新误报为功能实现。

## 14. 工作区隔离、检查点与 Turn 结算（T3 Code 参考，2026-12-08）

- Worker/Task 可绑定独立 Workspace ID；Workspace Provider 负责创建、定位、快照、清理和恢复工作区。Worker 契约只引用 Workspace ID，不暴露宿主机绝对路径。
- V1 可先使用受控目录和内容 Manifest；Git worktree 是可选后端，不是任务隔离的唯一实现，更不是 OS 安全沙箱。
- 每个工作区保存基线摘要、任务版本、变更文件清单和检查点 ID。检查点应可比较、可验证、可回滚；快照不应为了记录执行状态而自动产生用户可见提交。
- Agent Turn 结束与后续 Diff/Artifact/检查点提交分开记录。Turn 结束后，任务状态可以进入 FINALIZING，后处理完成后才进入最终终态。
- 回滚必须协调 Workspace 与 Agent Runtime Session；如果 Agent Runtime 无法回滚对话状态，必须拒绝原地回滚或建立新的恢复会话，不能让文件和对话上下文静默错位。
- Workspace 清理必须检查任务状态、引用、未提交变更和保留策略；有活动任务或未保存变更时不得自动删除。
- 本项目开发分支约束与 Bot 产品的 Workspace 能力分开：Bot 仓库仍只有 main 与 testing；任何开发代理不得自动创建其他开发分支。

验收补充：
- [ ] 两个并发 Worker 使用不同 Workspace 时，文件变更不会相互覆盖。
- [ ] 检查点可验证基线和变更摘要，恢复不会污染主工作区。
- [ ] Turn 结束与 Artifact/Diff 后处理分别有状态和故障恢复测试。
- [ ] 文件回滚与 Agent 会话不兼容时，操作在修改文件前被拒绝。
- [ ] 活动任务、未提交变更和有效引用阻止自动清理。
