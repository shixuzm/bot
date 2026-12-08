# PRD-06：结果汇聚、证据管理与验收报告

> 状态：规划完成，尚无运行时代码。上位文档：[PRD](PRD.md)、[架构基线](PRD-00.md)。前置：PRD-03、PRD-04；可选消费 PRD-05 协作记录。后续：PRD-07 桌面应用、PRD-09 进化引擎、PRD-10 知识库。

## 1. 目标

建立独立于 Agent Runtime 和 UI 的结果汇聚服务，将任务目标、批准版本、执行步骤、Worker 结果、Artifact 和可验证证据汇总为可审计的最终报告。核心原则：**报告结论必须由证据支持；模型自述、消息数量或多数意见不能替代验收证据。**

成功条件：
- 每个结果都能追溯到 TaskPackage 版本、Run、Attempt、Worker 和来源。
- 每项验收标准得到 satisfied、not_satisfied 或 inconclusive 的显式判定。
- 缺失、冲突、过期或不可验证的结果不会被标记为成功。
- 汇聚过程幂等、可恢复、可重算，且不改变 Worker 原始事实。
- 报告可导出、可供 UI 展示，并可被 PRD-09 作为受控证据消费。

## 2. 范围与非目标

交付 Result/Artifact/Evidence 契约、结果收集、来源校验、验收规则执行、冲突处理、最终报告、持久化与恢复、导出和生命周期治理。

不做自动修复、自动重跑非幂等任务、模型自行批准结果、远程 Artifact 服务、复杂数据湖、强制引入向量数据库或把 PRD-05 聊天记录作为唯一事实源。

## 3. 架构与职责

PRD-06 是 Artifact 内容/元数据、Evidence、ResultSubmission、AggregationSnapshot 和 FinalReport 的唯一权威管理域。汇聚服务消费 PRD-04 的 Worker/RunAttempt 执行事实、PRD-03 的任务版本/验收标准/任务状态事件；可读取 PRD-05 消息作为解释性上下文，但不能以消息替代执行证据。PRD-04/08 只能通过受控暂存与提交接口上传 Artifact；其他模块只持有稳定 Artifact ID/受控引用，不得维护第二份权威内容。

```text
Task Version + Acceptance Criteria
             |
Worker Results + Artifacts + Evidence
             |
Validation / Provenance / Conflict Resolver
             |
Acceptance Evaluator
             |
Immutable Result Snapshot + Report
```

服务只负责收集、验证、判定和报告，不负责执行任务或修改审批。领域接口不得依赖 UI、具体 Agent 框架或 Provider SDK。

## 4. 核心数据模型

| 实体 | 关键语义 |
| --- | --- |
| ResultSubmission | Worker/remote_node 对某一 Run/Attempt 提交的不可变结果；记录 submitter_principal_id、policy_decision_id、幂等键和内容摘要 |
| ArtifactRef | Artifact ID、类型、大小、内容摘要、存储位置引用、creator_principal_id、关联任务版本/Run/Attempt 和访问策略 |
| EvidenceRecord | 证据类型、来源、采集时间、校验方式、摘要和关联验收项 |
| AcceptanceCriterion | 可机器判定或需人工判定的任务验收条件 |
| CriterionEvaluation | satisfied/not_satisfied/inconclusive、证据引用、评估器版本和理由 |
| AggregationSnapshot | 某一时点输入集合与汇聚算法版本的不可变快照 |
| FinalReport | 结论、范围、证据索引、未解决问题、风险和报告版本 |

Artifact 内容与元数据分离。元数据保存 hash、size、media_type、source Worker、task/version/run/attempt、时间和访问策略。内容摘要采用明确算法版本；不得把路径本身当作内容身份。

EvidenceRecord 必须区分机器证据、结构化工具结果、测试结果、文件/目录摘要、外部服务回执和人工确认。每种证据记录验证方法与可信边界。

## 5. 结果提交与验证

1. Worker/remote_node 必须以 PRD-00 定义的 Principal 调用统一 Policy 接口；只能为其获分派的任务版本和 Attempt 提交结果。
2. 接收端校验 Principal 状态、当前 PolicyDecision、任务授权、版本摘要、提交幂等键和 Schema；调用方自报的 owner/project/path 不能作为授权依据。
3. 校验 Artifact 引用是否存在、大小/类型/摘要是否匹配、是否属于允许的工作区。
4. 对路径、符号链接、压缩包条目、MIME 和文件名执行安全检查；禁止路径穿越和工作区逃逸。
5. 原始提交不可变保存；修正通过新版本/新提交表达，保留历史关系。
6. 重复提交返回既有结果；相同幂等键但内容摘要不同必须拒绝。
7. 部分成功、执行中断、超时、取消和结果未知均需显式表达，不能统一映射为失败或成功。

## 6. 验收评估与冲突处理

每项 AcceptanceCriterion 必须定义：
- 可验证条件和适用任务版本；
- 评估方式（自动、人工或混合）；
- 所需证据类型及最低证据要求；
- 评估器/规则版本；
- 无证据、证据冲突、证据过期和无法判断时的处理。

评估状态：
- `satisfied`：证据满足标准；
- `not_satisfied`：证据明确显示未满足；
- `inconclusive`：证据不足、冲突或无法可靠判定。

报告整体不得简单以多数 Worker 投票决定。冲突必须列出来源和差异；必要时请求人工复核。LLM 可协助摘要或提出解释，但不得独自把不可验证主张提升为 satisfied。任何模型辅助判定都必须标注模型、输入证据引用、提示/规则版本和不确定性，且由可验证规则或人工批准完成最终判定。

## 7. 持久化、版本与恢复

V1 使用本地存储（SQLite 元数据 + 文件系统 Artifact 内容，具体实现由 ADR 确认）。PRD-06 是正式 Artifact 的唯一权威写入域。Worker/remote_node 先写入隔离暂存区，接收端校验主体、任务/Attempt 授权、工作区范围、大小/类型/路径和摘要后才原子提交为正式 Artifact。提交、Artifact 写入和聚合快照之间须定义可恢复事务流程：先写临时对象、校验摘要、原子提交元数据，再清理孤儿对象；崩溃后可检测并恢复或隔离半成品。未提交对象不能被报告、知识库或其他模块作为正式证据引用。

Artifact Store 必须实现 PRD-00 第 12.15 节 Snapshot Adapter：一致性快照只导出正式已提交对象及其元数据；暂存对象、孤儿对象和未完成上传必须单独标记并排除在正式快照之外。快照水位内的 Artifact ID、内容摘要、ResultSubmission 和 Evidence 引用必须闭合。文件系统对象与 SQLite 元数据无法在同一底层事务提交时，使用持久化提交日志/状态机和幂等恢复；不得仅依赖进程内异常回滚。

AggregationSnapshot 固定引用任务版本、输入 ResultSubmission 集合、Evidence 集合和评估器版本。相同输入与相同规则版本应可重复计算出一致结果；规则升级产生新快照，不覆盖旧报告。报告重算不得修改 Worker 原始结果。

## 8. 数据生命周期、导出与隐私

- Artifact 默认位于本地工作区，采用随机/内容安全命名，访问通过内部 ID。
- 文件类型、大小、总配额和保留期限可配置；超限明确拒绝。
- 导出包包含 manifest、报告、必要 Artifact 和摘要校验；明确排除秘密、凭据、临时文件和不应分享的个人数据。
- 导入前校验格式版本、路径、摘要、大小和签名/来源信息（签名若未支持则明确标记未验证）。
- 删除遵守任务、审批、审计和用户数据生命周期；清理可删除的预览、缓存、导出副本等派生数据。必要的最小审计记录与内容删除边界必须说明；引用仍有效时不得静默删除其唯一证据内容。
- 删除先撤销 Artifact 的新访问并写入 tombstone，再按引用图执行幂等清理；共享对象在所有有效引用/保留义务解除前不得物理删除。任务删除不能自动破坏其他任务/项目仍引用的证据。
- 活动存储删除不代表历史备份中的副本已消失；备份保留与销毁策略遵循 PRD-00 第 12.15 节，并向用户说明。
- 日志不写入秘密或不必要的 Artifact 原文。

## 9. 实施切片

| 切片 | 内容 | 出口条件 |
| --- | --- | --- |
| 06.1 | Result/Artifact/Evidence 契约与 ADR | 来源、版本、摘要、权限和不可信输入边界评审通过 |
| 06.2 | Artifact Store 与元数据持久化 | 原子提交、摘要校验、孤儿清理、路径安全测试通过 |
| 06.3 | ResultSubmission 接收与来源验证 | 越权、重复、伪造版本、损坏内容测试通过 |
| 06.4 | Acceptance Evaluator 与冲突模型 | 三态判定、缺失/冲突证据测试通过 |
| 06.5 | AggregationSnapshot、报告与恢复 | 幂等重算、崩溃恢复、版本回溯测试通过 |
| 06.6 | 导出/导入、隐私、性能和最终审查 | 导入攻击、配额、删除、兼容性测试通过 |

## 10. 验收标准

- 所有结果可追溯到任务不可变版本、Run、Attempt、Worker。
- Artifact 摘要、大小、类型和权限经校验；路径逃逸被阻止。
- 相同输入与规则版本汇聚结果确定且幂等。
- 每项验收条件均有三态结果及证据引用。
- 缺失、冲突、过期、伪造或不可验证证据不能被宣称满足。
- 模型生成的解释不能替代原始证据或人工授权。
- 崩溃恢复不会丢失已提交结果，也不会把半成品当作完整 Artifact。
- 报告版本可回溯；规则更新不覆盖旧报告。
- 导出/导入、删除、备份和敏感信息排除有测试。
- PRD-09 只接收经治理的评估证据；PRD-07 可通过稳定 API 展示报告。

## 11. 依赖与参考边界

PRD-03 提供任务版本、验收标准和事件；PRD-04 提供执行事实；PRD-05 消息只作为辅助上下文；PRD-07 展示结果；PRD-09 消费可信评估证据。可参考 OpenHands、Opik、DBOS/Restate 等项目的 Artifact、评估和可观测性思路，但不得照搬其内部数据模型或把外部运行时引入 V1。

## 12. 完成定义

只有 Artifact 生命周期、来源校验、验收判定、冲突处理、恢复、导入导出、安全测试和用户可读报告全部通过，才可标记完成。生成一份汇总文本不构成阶段完成。

## 13. 检查点差异与逐步骤证据评估补充（2026-12-08）

- 结果汇聚可消费 PRD-04 的 Workspace Checkpoint/Diff 引用，但 PRD-06 仍是 Artifact、Evidence、ResultSubmission 和验收报告的权威域。
- 每个步骤可关联输入状态、执行动作、工具回执、输出摘要、Artifact 引用、错误类别和对应验收标准；评价结果不能替代原始事件或 Artifact。
- 逐步骤 Rubric 可作为解释性评估辅助：每条标准必须关联 TaskPackage 版本、步骤 ID、评估器/Rubric 版本和支持证据；允许 satisfied、not_satisfied、inconclusive。
- 评估器生成的理由和分数只作为判定依据之一。若没有可验证证据，必须返回 inconclusive；不能因模型评分高而覆盖失败事实。
- 对比不同 Rubric/评估器版本时，固定同一批输入与锚定样本；报告版本化保存，不能覆盖旧结果。

验收补充：
- [ ] 每条步骤评估可追溯到任务版本、执行事实、评估器版本和证据。
- [ ] Rubric 变化后旧报告可复现，新旧评估可并列比较。
- [ ] 仅有模型自评/评分而无证据时不能判定任务成功。
