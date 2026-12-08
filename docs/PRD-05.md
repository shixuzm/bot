# PRD-05：内部群聊与多 Agent 协作消息系统

> 状态：规划完成，尚无运行时代码。上位文档：[PRD](PRD.md)、[架构基线](PRD-00.md)。前置：PRD-03、PRD-04；隔离执行遵循 PRD-04.5。后续消费者：PRD-06、PRD-08、PRD-09。

## 1. 目标

建立内核级、可持久化、可审计的 Agent/Worker 协作消息机制。它不是外部 IM，也不是不受约束的自由聊天。消息必须受任务版本、执行轮次、身份和权限约束。

成功条件：
- 每条消息有稳定 ID、Schema 版本、发送者、目标、任务/Run 关联、时间和 trace。
- 支持定向消息、任务频道广播、受控工作认领。
- 持久化投递与消费状态，重复投递不重复产生业务副作用。
- 消息不能授予权限、批准任务或改变任务状态。
- PRD-06 通过稳定接口读取协作记录和结构化结果。
- V1 使用本地 SQLite，不引入分布式消息代理。

## 2. 范围与非目标

交付消息领域契约、身份/频道、路由/广播/认领、持久化日志、投递回执、幂等消费、权限校验、审计和故障测试。

不做外部 IM、多租户公共消息服务、任意 Agent 自由发现、跨机器传输（PRD-08）、默认并行调度、自然语言命令解释，也不以向量库替代消息日志。

## 3. 架构边界

消息服务是 Bot 内核协作服务。Agent Runtime 通过公开 API 发送/接收；消息服务只负责身份验证、授权、持久化、路由和投递，不负责推理、审批或工具执行。

```text
Agent / Worker
  -> Collaboration API
  -> Identity + Policy + Router
  -> Message Repository + Delivery Ledger
  -> SQLite (V1)
```

不得依赖桌面 UI、Provider SDK、Agent 框架私有类型或 PRD-08 网络实现。

身份统一使用 [PRD-00 第 12.14 节](PRD-00.md) 的 Principal：`local_user`、`system_service`、`agent`、`worker`，远程节点身份由 PRD-08 扩展为 `remote_node`。Message Envelope 的 sender_id 必须引用内核签发的 principal_id；sender_kind 只能是服务端派生展示字段，不能作为认证凭据。Agent 身份绑定运行实例/会话，Worker 身份绑定 WorkerAssignment、Run/Attempt 和生命周期；失效或撤销的 Principal 不得继续操作。

V1 频道：任务频道（绑定 TaskPackage 版本和 TaskRun）、定向收件箱、只允许内核写入的系统事件流。成员资格由内核按任务分派与授权计算。

## 4. 消息契约

Message Envelope 至少包含：
- message_id、schema_version、conversation_id/channel_id；
- task_id、task_version、run_id、attempt_id（适用时必填）；
- sender_id、sender_kind、recipient；
- message_type、correlation_id、causation_id、idempotency_key；
- sequence、created_at（UTC）、payload、trace_id。

发送者身份、sequence、接收时间等服务端字段由内核生成，不信任调用方值。Payload 按类型使用独立版本化 Schema。未知字段遵循明确的兼容策略；未知安全关键字段或不支持的 Schema 版本必须拒绝。

V1 类型限定为 task_update、work_request、work_claim、work_result、status、question、human_input_required、error、ack、system_event。system_event 仅内核可写。自然语言正文不得解释为命令；未来控制类消息必须另行定义 Schema、权限和审批。

消息大小、嵌套深度、列表长度、附件数均设上限。大型文件/日志通过 Artifact 引用传递，不内嵌正文。路径、URL、MIME 和外部 ID 均需验证。

## 5. 路由、广播与认领

- 路由目标必须属于当前任务授权范围；频道广播只面向有效成员。
- 跨任务、失效身份、未知接收者和越权访问必须拒绝并留下安全审计。
- 广播是对频道成员创建可追踪投递记录，不承诺网络 exactly-once；通过 message_id/idempotency_key 保证消费幂等。
- 工作认领必须由内核在事务中检查工作项状态、主体资格和授权，并原子地变更状态；并发竞争仅允许一个成功者。
- Worker 不得通过消息调用未授权工具、修改他人上下文或扩大任务范围。

## 6. 持久化与一致性

V1 SQLite 至少保存 Conversation/Channel、授权成员快照或可重建关系、Message、Delivery/Receipt、WorkItem Claim 和任务事件关联。 消息库必须参与 PRD-00 第 12.15 节全局快照屏障，导出一致性 Message/Delivery/Receipt/Claim 状态及 sequence/cursor；跨域 Outbox/Inbox 状态必须与其对应事务水位闭合。

任务状态事实以 PRD-03 状态机/事件为准；消息仅是沟通记录。若一个业务动作同时写消息与任务事件，优先在同一事务提交；跨存储时必须采用 Outbox/Inbox 或可恢复 Saga，定义中间状态、幂等键和补偿/人工核验。不能出现“消息显示成功但任务状态未提交”。跨域投递按至少一次处理，不承诺 exactly-once。

投递状态至少包含 pending、delivered、acknowledged、processed、failed、expired。投递失败不等于业务动作失败。频道内 sequence 由存储层分配；不承诺跨频道全局顺序。相同 message_id 重复提交返回既有结果；同一幂等键对应不同 payload 摘要时拒绝。乱序按 sequence/causation_id 处理，不用时间戳猜测因果。

定义保留、归档、删除和 Artifact 生命周期。删除遵循 PRD-00 第 12.15 节：先撤销访问并 tombstone，再幂等清理消息正文、附件引用和派生索引；不得删除 PRD-03 的任务状态/审批等权威事实，也不得把历史备份残留误报为已彻底销毁。保留最小审计元数据时须脱敏并告知用户。
消息记录和 Delivery 派生状态必须参与全局快照；恢复后重复投递/消费仍由原幂等键去重，不得因恢复重发已确认的非幂等操作。

## 7. 安全、隐私与可观测性

1. 每次读写执行身份、任务范围和频道权限检查。
2. 消息、附件和 Agent 输出均是不可信输入，可能含提示注入或伪造指令。
3. 消息不能提升权限、批准任务、覆盖系统指令或绕过 Policy。
4. 日志仅记录必要元数据和脱敏摘要；不得记录 Key、秘密 Header 或不必要的敏感原文。
5. 对消息大小、频率、广播扇出、待处理队列和循环转发设置上限及终止条件。
6. 使用 message_id、trace_id、task_id、run_id 关联消息、投递和执行记录；指标覆盖写入失败、延迟、重复率、失败率、积压和认领冲突。
7. 消息系统故障不能改变 PRD-03/04 中的任务事实，也不能让任务被误判完成。

## 8. 实施切片

| 切片 | 内容 | 出口条件 |
| --- | --- | --- |
| 05.1 | Envelope、类型 Schema、身份/频道契约 | 版本、非法输入、身份伪造测试通过 |
| 05.2 | SQLite Repository、序号、幂等和迁移 | 重复写入、并发序号、回滚、重启恢复通过 |
| 05.3 | 定向路由、广播、权限检查 | 跨任务、失效身份、越权测试通过 |
| 05.4 | Delivery Ledger、回执、消费幂等 | 重复投递、乱序、失败恢复通过 |
| 05.5 | WorkItem 认领、Worker 生命周期集成 | 认领竞争仅一个成功；失效 Worker 被拒绝 |
| 05.6 | 诊断、保留策略、完整审查 | 安全、迁移、兼容和资源限制测试通过 |

## 9. 验收标准

- Schema 版本策略和未知版本处理明确。
- 发送者身份不可伪造，跨任务/频道越权被拒绝。
- 任务事件与消息记录不存在未定义的双写假成功。
- 重复提交、回执和消费幂等；乱序、崩溃和存储故障有确定结果。
- 消息不能批准任务、扩大权限或触发未授权工具。
- 结果和 Artifact 可追溯到任务版本、Worker 和执行轮次。
- 备份恢复、迁移、删除和保留策略有自动化测试。
- 主任务状态不依赖群聊投递成功。
- 所有测试实际运行；未验证能力标记为不支持。

## 10. 相邻阶段与参考边界

PRD-03 是任务/审批/Run 事实源；PRD-04 是 Worker 执行事实源；PRD-04.5 提供隔离后端；PRD-06 消费结构化结果与 Artifact，不把聊天共识当验收证据；PRD-08 只能增加传输 Adapter 并复用本阶段契约；PRD-09 只消费脱敏且经过证据治理的经验；PRD-10 不默认摄入普通消息日志。

参考 Pachat、Pachca OpenAPI、A2A、MCP 等公开设计，只吸收契约、Schema 和协作可观测性，不直接把外部协议类型变成内部领域模型。代码复用须通过总 PRD 的许可证、维护、安全和供应链审查。

## 11. 完成定义

只有契约、持久化、权限、投递、认领、恢复、测试、文档和审查全部通过才可标记完成。仅实现聊天 UI 或发送接口不构成阶段完成。
