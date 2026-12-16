# PRD-00：产品基础设定与架构边界

> **文档定位：** 项目长期基础约束与架构决策记录。  
> **状态：** 基础架构基线已完成；2026-12-08 已纳入混合模型路由、Evolution Engine 与 Knowledge Engine 的架构决策，实施细节分别见 PRD-02、PRD-09、PRD-10。  
> **上位需求：** [项目总 PRD](PRD.md)。  
> **阶段路线：** [项目阶段索引](PRD.md)。

本文只定义产品定位、系统边界、核心实体、长期决策、非目标和阶段关系。阶段实施细节分别见 PRD-01 至 PRD-10 的专项文档；PRD-04.5 是 Worker 隔离子阶段。

## 1. 产品定位

Bot 是一个以本地运行的 Python Agent 内核为中心、支持多个 AI Provider 的任务协作系统。它不只是聊天客户端，而是通过 Agent、MCP 工具、人工审查和 Worker 协作完成任务。

V1 核心闭环：

1. 用户提交任务和约束。
2. 主 Agent 分析任务，生成执行草案与结构化任务包。
3. 用户审查任务包，明确批准或驳回。
4. 只有获批任务才允许进入 Worker 分发。
5. Worker 执行并回传状态、产物和错误。
6. 内核汇聚结果，依据验收条件形成结果报告。

V1 最终以本地桌面应用壳作为主要交互入口。Bot 内核负责业务规则；应用壳负责配置、输入、审查、状态和结果展示，不承载 Provider 适配、任务审查规则或调度策略。

## 2. V1 范围

- 多 Provider Profile 与模型接入。
- 模型目录、能力状态和来源管理。
- 已明确支持的 Provider 额度状态查询与缓存。
- 主会话、任务草案和结构化 TaskPackage。
- 人工批准/驳回审查闸门。
- 同进程、串行、隔离的 Worker 分派。
- Worker 状态、结果和错误回传。
- 结果汇聚、验收检查和报告。
- 本地配置、加密凭据、模型目录缓存、会话与任务记录。
- 本地桌面应用壳。

V1 优先完成稳定、可测试的本地闭环，不以功能数量替代可靠性。

## 3. 非目标

V1 不包含：

- 微信、Telegram、Discord 等外部 IM 机器人接入。
- 服务端多用户、远程账号体系、支付或会员系统。
- 虚拟 Key、Key 池、面向第三方的独立公共模型网关服务、限流、熔断、负载均衡和自动故障转移。Bot 内部基础模型路由与可选外部网关接入属于 V1 范围，不属于此处所称的网关转发治理功能。
- 后台定时额度轮询、Token 成本看板和缓存命中率统计。
- Worker 自动重试、自动模型降级。
- 首轮 Worker 并发互通；该能力在内部群聊阶段评估。
- 远程 Worker 分发。
- Node/TypeScript 对等实现。
- 将网页抓取结果作为模型能力或额度数据的权威来源。

## 4. 分层架构与依赖方向

| 层 | 职责 | 边界 |
| --- | --- | --- |
| Agent Runtime | PydanticAI Agent 生命周期、会话与 MCP 工具挂载 | 只依赖 Bot 统一模型调用入口，不直接选择 Provider 或读取凭据明文 |
| Evolution Engine（进化引擎） | 经验采集、诊断、提案、隔离实验、证据评估、策略版本和回滚 | Bot 核心服务；不属于某个 Agent/Skill，不依赖具体 Agent Runtime；不能绕过 Policy/Approval/Sandbox 修改生产系统 |
| Knowledge Engine（知识库引擎） | 知识源管理、导入解析、版本化存储、索引、混合检索、权限过滤与引用构建 | Bot 核心服务；不属于某个 Agent/Skill，不依赖具体 Agent Runtime；检索内容不能授予权限或覆盖系统指令 |
| 模型路由层 | 统一模型入口、Route/Profile 绑定、路由决策与路由结果 | 不实现厂商协议细节；不承担任务/审批逻辑 |
| Provider/Gateway 接入层 | 按协议注册的 Adapter/Registry、Profile/Factory、模型目录和能力解析 | 直连 Provider 与同协议 Gateway 复用 Adapter；仅协议语义不同时使用专用 Adapter；不承载 Agent 任务逻辑 |
| Identity & Policy Core | Principal 生命周期、统一 PolicyDecision、能力委托与授权审计 | 所有入口共用；Approval 仍由 PRD-03 管理，Policy 不取代审批 |
| 审查闸门 | TaskPackage 状态机、批准/驳回和审查记录 | 未批准任务不得分发 |
| 分发层 | Worker 接口、指派、状态和结果回收 | 执行后端可替换 |
| 群聊模块 | Worker 消息契约、广播、认领和会话日志 | 属于 Bot 内部功能，不是外部 IM |
| 汇聚层 | 结果收集、验收规则检查和报告 | 不替代 Worker 执行 |
| 本地存储与 Snapshot Coordinator | Repository/Backend、跨领域一致性快照、恢复编排、数据迁移和派生数据生命周期协调 | 各领域仍拥有自身权威数据；快照通过 Snapshot Adapter 协调，不允许跨域直接写表或复制活动目录 |
| 应用壳 | 设置、任务审查、运行状态和结果视图 | 只调用内核接口，不写业务规则 |

依赖方向应由应用壳指向内核公开接口；Agent 使用 Provider 统一接口；Provider Adapter 隔离外部协议；存储通过明确的 Repository/Backend 契约访问。避免跨层直接访问内部实现。

## 5. 核心实体

| 实体 | 说明 |
| --- | --- |
| ProviderProfile | 一个服务入口配置；可关联多个模型，并可选默认模型 |
| ModelMeta | 模型 ID、展示名、上下文/输出限制、能力状态、来源和更新时间 |
| QuotaStatus | 额度/余额状态、金额、货币、查询时间和错误状态 |
| Principal | 内核签发的主体身份，区分 local_user/system_service/agent/worker/remote_node；保存签发者、状态与作用范围 |
| PolicyDecision | 对主体、动作、资源和上下文的版本化 allow/deny 决策及审计依据 |
| CapabilityGrant | 受限、短时效、可撤销的能力委托，不可扩大委托方权限 |
| Artifact / EvidenceRecord | 经验证提交的内容对象与证据记录；权威生命周期由 PRD-06 管理 |
| TaskPackage | 用户任务、Agent 草案、执行步骤、产物引用、审查与分派状态 |
| TaskPackageVersion | TaskPackage 的不可变版本快照、版本号和内容摘要 |
| ReviewDecision | 绑定具体 TaskPackageVersion 的批准/驳回结论、备注、审查者和审查时间 |
| WorkerAssignment | 任务包到 Worker 的分派记录、状态、结果引用和错误 |
| AgentMessage | 会话或 Worker 之间的消息记录；消息契约在 PRD-05 细化 |
| ExperienceRecord | 由任务/执行/验收事实形成的可追溯经验记录；结构与生命周期见 PRD-09 |
| ImprovementProposal | 具有证据、基线、风险、评估计划和回滚方案的候选改进 |
| StrategyVersion | 经评估/授权发布的策略快照，具有版本、适用范围、状态和回滚关系 |
| KnowledgeSource / KnowledgeDocument | 知识来源与逻辑文档身份，保存来源、集合、权限和生命周期 |
| DocumentVersion / KnowledgeChunk | 不可变文档版本与可定位内容片段，保存哈希、位置映射和解析器版本 |
| KnowledgeCollection | 按项目/主题组织知识并绑定访问策略 |
| KnowledgeRelation | 可选的实体/文档关系，必须保留来源和证据引用 |
| SnapshotManifest / RestoreJournal | 版本化备份资源清单、快照水位、校验摘要和可恢复的恢复阶段记录；不取代各领域数据所有权 |


基本关系：

```text
ProviderProfile 1 ── n ModelMeta
ProviderProfile 1 ── 1 QuotaStatus
TaskPackage     1 ── n TaskPackageVersion
TaskPackageVersion 1 ── n ReviewDecision
TaskPackageVersion 1 ── n WorkerAssignment
WorkerAssignment 1 ── n AgentMessage
```

ReviewDecision 必须绑定被审查的不可变版本及内容摘要；一次任务可因修改、驳回后重提或审批失效而产生多条审查记录。WorkerAssignment 必须引用实际执行的任务版本，不能只引用会变化的任务当前态。

字段和状态枚举由对应实现阶段定义；本文件不提前锁死尚未验证的实现细节。Evolution Engine 与 Knowledge Engine 是并列的 Bot 内核服务：前者管理运行经验和策略进化，后者管理用户/项目知识；二者通过显式授权的引用与发布接口协作，不共享未经治理的存储或信任等级。

## 6. 已锁定产品与技术决策

### 6.1 Provider 与外部协议

- V1 预设入口分为自定义 Provider、本地 OpenAI 兼容服务、通用 OpenAI 兼容网关。
- 不硬编码具体官方厂商预设；具体服务由用户配置。
- 不内置第三方中转服务商预设或 OAuth 账号预设。
- 协议标识预留：`openai_chat`、`openai_responses`、`anthropic_messages`、`gemini_native`。
- 首期正式实现 OpenAI Chat Completions 兼容协议；其他协议未实现和测试前必须标记为不可用。
- 内部接口统一；外部优先采用兼容性强的开放协议；厂商专有协议通过独立 Adapter 接入。
- 优先 HTTP/HTTPS、JSON、适用时 SSE、Bearer Token 和自定义 Header。模型目录端点（如 `/v1/models`）为可选能力，不是调用模型的前置条件。
- 协议格式兼容不等于行为完全一致；工具调用、图像、推理参数、流式事件和错误格式必须通过能力声明与契约测试确认。

### 6.2 模型目录与能力

- 模型目录可远程拉取；离线使用最近一次本地缓存。
- 不提供目录接口的服务允许手动指定模型 ID。
- 能力状态为 `UNKNOWN`、`SUPPORTED`、`UNSUPPORTED`。
- 首轮能力字段：`tool_use`、`image_in`、`reasoning`；推理档位另行记录，避免把厂商 thinking 与 effort 混为同一档位名称。
- 能力来源优先级：用户手动覆盖 > 可信的 Provider 官方元数据/服务端声明 > 远程目录 > UNKNOWN。
- 每个能力字段独立记录来源和更新时间；未知能力不得推断为支持。
- 子代理及群聊分发只选择已确认支持 `tool_use` 的模型。

### 6.3 额度状态

- 额度查询按 Provider 单独适配，不假设存在通用余额 API。
- 首个适配器目标为 DeepSeek；仅展示官方接口实际提供的总余额、赠金、充值余额和货币。
- 官方接口未提供的已用量、额度上限、利用率、重置时间和套餐名保持空值，不反推、不猜测。
- 未知 Provider 标记为 `unsupported`。
- 用户手动刷新；打开界面只读取上次有效缓存，不做后台定时轮询。
- 解析失败时保留上次有效缓存并显示错误状态，不阻断模型对话。

### 6.4 Worker 与群聊

- 首轮 Worker 为同进程 Agent 实例，串行派发，彼此隔离。
- Worker 首轮不直接通信；失败后回传失败状态，不自动重试、不自动降级。
- 演进顺序：先串行后并发，先隔离后互通。
- PRD-05 的内部群聊是 Bot 功能模块；并发派发策略在该阶段评估。
- Worker 进程隔离和远程 Worker 分发分别作为独立后续切片，保持 Worker 契约稳定。

### 6.5 本地存储与凭据

- Key 和自定义请求头采用本机加密存储；当前方案使用已锁定依赖 `cryptography` 的 Fernet。
- Profile 元数据不保存请求头明文；敏感值通过凭据后端抽象访问。
- 系统凭据库（keyring）后置；V1 先定义后端协议，不强制引入 keyring 依赖。
- 本地配置文件是日常配置主入口；`.env` 仅作为高级用户命令行兜底。
- Key、请求头、余额响应明细和远程原始缓存不得进入日志、版本库或远程服务。
- 密钥丢失可能导致已加密凭据不可恢复，必须明确告知用户并制定安全备份/恢复说明。

### 6.6 订阅与发布

- 不自建支付、会员或账号体系。
- V1 只预留外部订阅/授权状态接口和状态字段，不接具体厂商、不实现内置登录。
- 首个可公开版本完成前主仓库保持私有；公开发布时从私有主仓导出或复制到独立新仓库，不直接将私有主仓改为 public。
- 发布前完成依赖许可证审计和第三方声明整理。

## 7. 开放事项与风险

| 事项 | 当前状态 | 后续处理 |
| --- | --- | --- |
| 目标操作系统 | 未定；当前开发环境为 Linux | 桌面壳阶段前确定支持矩阵 |
| GUI 框架 | 延后选择 | 内核接口稳定后比较维护状态、打包成本和可访问性 |
| 凭据密钥恢复 | 本地密钥文件方案 | 明确权限、丢失风险和用户恢复指引 |
| 外部 API 漂移 | Adapter 隔离 | 对解析失败保留缓存并增加契约回归测试 |
| 配置与环境变量 | 本地配置为主，`.env` 兜底 | 避免双配置源长期分叉 |
| 许可证 | 仅参考第三方架构 | 引入依赖或代码前复核许可证及义务 |

## 8. 阶段映射

| 阶段 | 目标 | 状态口径 |
| --- | --- | --- |
| PRD-00 | 产品基础设定与架构边界 | 已完成 |
| PRD-01 | Python 项目骨架与 MCP 自检 | 已完成 |
| PRD-02 | Provider 注册表、协议抽象、本地 Profile/凭据/缓存 | 契约基础已落地；整体待验收 |
| PRD-03 | TaskPackage 版本化、任务/Run、审批与恢复 | 专项计划已完成；待开发 |
| PRD-04 | 同进程串行 Worker、有限执行、暂停/恢复 | 专项计划已完成；待开发 |
| PRD-04.5 | Worker 子进程隔离与本地执行沙箱 | 专项计划已补齐；待开发 |
| PRD-05 | 内部协作消息、身份/频道、路由、投递与认领 | 专项计划已补齐；待开发 |
| PRD-06 | 结果汇聚、Artifact/Evidence、验收与报告 | 专项计划已补齐；待开发 |
| PRD-07 | 本地桌面应用、交互工作台、升级迁移 | 专项计划已补齐；待开发 |
| PRD-08 | 远程 Worker、安全通信、节点身份与结果验证 | 专项计划已补齐；后置 |
| PRD-09 | 底层自我迭代进化引擎 | 架构与计划已定义；尚无运行时代码 |
| PRD-10 | 底层知识库引擎 | 架构与计划已定义；尚无运行时代码 |

PRD-04.5 是 PRD-04 的隔离子阶段，不改变主阶段编号。Node/TypeScript 对等实现移出主交付路线，只有明确跨语言需求时另行立项。详细依赖、进入/退出条件和验收标准以 [项目总 PRD](PRD.md) 及各专项文件为准。

## 9. 参考项目与许可证边界

参考项目只用于理解架构、接口和产品交互，不代表代码可直接复用。每次实际借鉴前重新核查仓库维护情况、许可证、关键源码、测试和依赖成本。

| 项目 | 已知许可证 | 参考边界 |
| --- | --- | --- |
| farion1231/cc-switch | MIT | Provider 预设、能力标记和本地配置思路；不复用 Rust/TS 代码 |
| jaraco/keyring | MIT | 后置系统凭据库抽象参考；不代表 V1 必须引入依赖 |
| ENTERPILOT/GoModel | MIT | 统一端点与协议适配思路；不复用 Go 代码 |
| shenald-dev/one-api | GPLv3 | 只参考注册表/Adapter 分层，不复制源码 |
| cogwheel0/conduit | GPL-3.0 | 只参考 Profile、能力标记和应用布局，不复制 Flutter/Dart 代码、控件或文案 |

许可证信息属于已记录的调研结论；在引入任何依赖或代码前仍须核对其当前许可证及传递依赖。

本轮候选项目与具体采用/不采用结论见 [开源项目调研与复用决策](OPEN_SOURCE_RESEARCH.md)。当前维持 PydanticAI + MCP + 自有 Provider 契约，不新增第二套 Agent Runtime；模型网关采用本文件 12.10 定义的 Bot 内置路由与可选外部网关适配，不引入必须依赖的第三方网关运行时。

## 10. 全局工程约束

1. `main` 是正式主线；`testing` 是长期测试专用分支。所有测试验证在 `testing` 进行，验收通过后再按明确步骤更新 `main`。
2. 不得擅自创建、删除或改名任何分支；尤其不得删除 `testing`。任何分支变更必须取得用户明确授权。
3. 每次 Git 写入前必须合并执行自检与项目审查。
4. 不要求创建 GitHub Pull Request；PRD-00、PRD-01 等是项目阶段编号。
5. 每个阶段开始前审查现有代码和相关 GitHub/Gitee 项目；核查许可证、维护状态、源码、测试与依赖成本。
6. 先明确目标、非目标、影响文件、测试和验收标准，再修改代码。
7. 外部接口优先兼容性强的开放协议；内部统一，厂商专有能力隔离在 Adapter。
8. 测试必须实际运行；未运行不得标记通过，失败不得通过跳过测试伪装通过。
9. 凭据不得进入日志、异常、测试快照、版本库或远程服务。
10. 阶段只有在实现、测试、审查和验收全部完成后才能标记为完成。

## 11. 变更规则

本文中的长期决策如需变更，必须同步评估 PRD、阶段索引、受影响的专项计划和现有代码；记录变更原因、兼容性影响和迁移方式。专项实现文档不得擅自覆盖本文的已确认边界。

## 12. 扩展架构调研后的补充约束（2026-12-08）

本节吸收 OpenClaw、DeepSeek Harness、MCP Python SDK、A2A、PydanticAI、LangGraph、DBOS、Temporal、OpenHands 等项目的公开设计经验。具体项目映射和许可证/风险记录见 [开源项目调研与复用决策](OPEN_SOURCE_RESEARCH.md)。

### 12.1 插件发现与加载顺序

插件必须采用先声明、后执行的生命周期：

1. Discovery：只发现插件目录和 manifest，不导入或执行插件运行时代码。
2. Metadata validation：校验 manifest Schema、插件 ID、版本、Host 兼容范围、依赖、文件路径、冲突和来源。
3. Enablement and policy：检查用户是否启用、权限声明是否符合策略、是否需要人工批准。
4. Runtime loading：只有前置校验通过后才加载；不可信 Native Plugin 不得在核心主进程直接执行。
5. Capability registration：插件注册的能力必须经过命名空间、版本、权限和冲突检查，再交由消费方使用。
6. Disable/uninstall：注册动作可逆；卸载时清理注册、事件订阅、进程、临时文件和托管资源，并记录结果。

静态 Skill/Bundle 只提供声明、指令或资源，不因被发现或安装而自动获得工具权限。插件不得依赖 Bot 内部私有模块，只能使用公开版本化 SDK。

### 12.2 内核与外部协议边界

- 内部 Agent、TaskPackage、Tool、Approval、Artifact、Event 使用 Bot 自有领域 DTO 和版本化 Schema。
- MCP、A2A、ACP、OpenAI-compatible API 均通过独立 Adapter 转换；不得让外部协议字段成为内部数据库的直接结构。
- 每个 Adapter 声明支持的协议版本、传输方式、认证方式、能力和不支持项。
- 兼容测试覆盖正常请求、未知字段、缺失字段、错误响应、超时、取消、重复消息和协议版本变化。
- MCP 首先服务于工具/资源接入；A2A 用于外部 Agent 互操作；ACP 用于编辑器/Agent Harness 接入。不得把三者混为同一内部 RPC 协议。
- 外部 Agent Card、manifest、工具 Schema、模型目录和远程响应均视为不可信数据，必须做 Schema、长度、URL、路径和权限验证。

### 12.3 任务持久化与可靠性边界

- V1 先使用 SQLite、自有状态机和事务，不要求 Postgres、Redis、Temporal 或独立消息代理。
- 每个任务/步骤具有稳定 ID、版本、状态、幂等键、尝试记录、开始/结束时间和错误分类。
- 对外部副作用记录“准备执行/执行中/已确认/结果未知”等状态；进程在执行后、确认前崩溃时不得假设操作未发生。
- 审批记录绑定不可变任务版本、动作摘要、策略版本、审查人和有效期；执行端必须再次验证。
- 只有纯计算或明确幂等操作可按策略自动重试；模型生成请求、付款/发送/删除等外部副作用不得默认自动重放。
- 当 SQLite 无法满足多进程/远程 Worker、跨节点调度或长期工作流需求时，再评估 DBOS、Temporal、Ledgence 等方案并提交 ADR。

### 12.4 执行安全与可信验收

- Policy、Approval、Sandbox/Workspace 是三个独立控制层：权限允许不代表审批完成；审批完成不代表执行环境安全；沙箱也不自动授予业务权限。
- 命令执行默认拒绝；按工具定义参数 Schema、可执行程序白名单、工作目录、环境变量过滤、超时、输出上限、资源限制和进程清理。
- 文件操作必须防范路径穿越、符号链接逃逸和竞态；网络工具必须有域名/IP/重定向/私网访问策略。
- 任务完成需要机器可验证证据，例如测试结果、文件哈希、结构化工具返回、状态快照或人工验收；模型自述不是唯一证据。
- 所有交互入口（CLI、MCP、桌面 UI、渠道 Adapter）必须复用同一 Policy/Approval 检查链。

### 12.5 可观测性和长期记忆边界

- 任务、Agent Run、模型调用、工具调用、审批和 Artifact 使用稳定关联 ID，事件具备 schema_version 与 sequence/cursor。
- UI/客户端断线不终止后台任务；重连后按 cursor 补拉事件，重复事件可去重。
- V1 先提供结构化本地日志和可选 OpenTelemetry 兼容 Trace；第三方观测平台为可替换 Adapter。
- 任务历史和 Artifact 溯源优先于自动长期记忆。跨会话记忆需单独定义来源、时效、冲突、隐私、删除和用户控制，不得无界收集。

### 12.6 依赖采用与升级门槛

任何新框架或服务必须通过以下决策门：明确解决的现有问题、与现有主路径的集成 Spike、固定版本、许可证/NOTICE 和传递依赖审查、安全威胁分析、性能/部署成本、兼容性测试、退出/替换方案。若只需要借鉴设计，不引入运行时依赖。

当前主路线不变：Python + PydanticAI + Bot 自有版本化领域契约 + MCP 优先的工具互操作；其余框架和协议按阶段、按真实需求逐步评估。


### 12.7 新增参考项目带来的边界补充（2026-12-08）

本节吸收 SemaClaw、DeepClaw、ContextForge、E2B Runtime、DBOS、Hatchet、Restate、Mem0、Letta Code、Graphiti、Cognee、Opik 和 Skyvern 的公开设计方向。详细仓库与许可风险见 [开源项目调研与复用决策](OPEN_SOURCE_RESEARCH.md)。

1. **插件默认关闭：** 第三方插件、Skill、Hook 和 MCP Server 必须由用户显式启用；安装/发现不等于授权。插件启停应可审计，卸载应执行可验证清理。
2. **权限分层：** Agent 提议、Policy 判定、人工 Approval、Sandbox/Executor 执行是不同环节；任何一层都不能替代其他层。
3. **单一 Runtime：** SemaClaw、DeepClaw、Letta Code 等仅作为机制参考。Bot 继续采用 Python + PydanticAI，不在 V1 并列部署多套 Agent Runtime。
4. **Gateway 后置：** MCP/A2A/REST/gRPC 统一代理与集中治理属于未来扩展。V1 保持 MCP Adapter 和 Bot 自有 ToolContract，不引入独立工具网关。
5. **持久化策略：** SQLite 是 V1 本地任务状态主路径。DBOS/Hatchet/Restate 等外部工作流平台只有在真实跨进程/分布式需求出现后才进行 PoC；Restate 的 BSL 1.1 许可必须单独评估。
6. **隔离威胁模型：** E2B microVM 可作为强隔离研究对象，但不得把 Docker、进程隔离、审批或工作区路径限制中的任何单项称为完整沙箱保证。
7. **记忆生命周期：** 长期记忆必须具备来源、创建/更新时间、有效期、冲突策略、用户可见性、导出和删除机制。时序知识图谱、向量记忆和 Agent 自修改上下文是不同能力，不能未经设计合并。
8. **浏览器自动化：** 浏览器只能作为受策略约束的 Tool/Executor；页面内容、DOM、截图和下载文件均为不可信输入。Skyvern 根 LICENSE 为 AGPL-3.0，未完成许可评估前只作设计参考。
9. **可观测性：** 先定义 Bot 自有事件与 Trace Schema、关联 ID 和敏感字段脱敏，再选择 Opik 等可替换后端；观测服务故障不得破坏核心任务状态。
10. **许可证准入：** 根 LICENSE、子目录许可、传递依赖、模型/素材许可必须分别核验；MIT/Apache-2.0、AGPL-3.0 和 BSL 1.1 不可混为一类。

以上约束不改变 V1 的本地优先、单一 Runtime、SQLite 任务状态和 MCP 优先路线。

### 12.8 多 Agent 协作与契约生成参考补充（2026-12-08）

新增 Pachat 与 Pachca OpenAPI 两项参考，性质不同：Pachat 是非开源产品；Pachca OpenAPI 是 MIT 根许可证的开源工程仓库。详细证据和阶段映射见开源项目调研与复用决策（OPEN_SOURCE_RESEARCH.md）。

1. **协作采用显式任务角色：** 可参考 Pachat 的群组线程、执行 Agent、Reviewer Agent、任务交接和人工决策，但 Bot 必须使用自己的 TaskPackage/WorkerContract/Approval 状态，不将群聊发言当作任务状态或完成证据。
2. **共享上下文遵循最小必要：** Agent 之间仅传递当前任务必需的输入、结果和证据；凭据、个人信息和无关私密上下文默认不共享。跨用户/跨群组隔离必须由内核保证。
3. **人工审批不可外包：** 第三方群组中的同意或按钮事件只有经过身份认证、任务版本/动作摘要绑定和 Bot 自身 Policy 校验后，才可成为有效审批输入。
4. **契约单一事实源：** 可研究 Pachca OpenAPI 以 TypeSpec 生成 OpenAPI、SDK、CLI 和 MCP manifest 的流水线；Bot 当前继续采用 Python/Pydantic 自有契约，不因参考项目引入 Bun/TypeScript 或替换 Provider Adapter。
5. **工具可见不等于工具可用：** MCP 工具清单、Token scope、服务端角色与 Bot Policy 必须共同决定实际可执行能力；Agent Skill 只提供操作知识，不授予权限。
6. **第三方渠道后置：** Pachca API/MCP 作为未来可选 Channel/Tool Adapter，不纳入 V1 必交付，也不改变本地优先和 MCP 优先的总体架构。

以上约束不改变单一 Agent Runtime、内核审批、SQLite 本地状态和外部协议 Adapter 边界。


### 12.9 事件驱动任务与有限执行轮次（Agent Autoloop 参考，2026-12-08）

参考 Agent Autoloop 的事件驱动和人工回答恢复机制，但保持 Bot 自有领域契约和 V1 阶段边界：

1. **长期事项与短轮次分离：** Task 表示长期目标，TaskRun/RunAttempt 表示有限执行轮次；每轮结束后保存检查点、回执和事件。
2. **等待时释放活动资源：** 等待用户澄清、审批或人工处理时，持久化等待状态并结束当前执行轮次；不得保持常驻 Agent 循环或持续消耗模型 Token。
3. **恢复创建新轮次：** 用户回答作为新事件追加；恢复时创建新的 RunAttempt，核验任务版本、审批、检查点、幂等键和外部副作用状态。
4. **执行端授权：** Prompt、Skill、Webhook、网页、消息、Agent 回执和 UI 状态都不是授权凭证；Policy/Approval 必须由内核在执行端复核。
5. **同进程阶段边界：** PRD-04 只实现同进程串行 Worker 和领域级上下文隔离；结束 coroutine/Agent turn 即可，不要求操作系统子进程退出。真正的子进程、系统身份、工作区/网络/资源隔离归 PRD-04.5。
6. **事件不可信：** 外部事件只能提供待处理资料，不得决定 Agent、工作目录、命令、权限或可信调度规则；事件采用版本化 Schema、稳定 ID、sequence/cursor 和幂等处理。
7. **保持 V1 最小化：** 不因参考项目提前引入 Node Runtime、插件 API、定时任务平台、Webhook 总线、分布式队列或第二套 Agent Runtime。

详细领域对象、状态机和验收要求分别见 [PRD-03](PRD-03.md) 与 [PRD-04](PRD-04.md)。本节是长期架构约束，不表示对应功能已实现。


## 12.10 混合模型转接路由决策（2026-12-08）

Bot 采用**自有统一模型路由接口 + 内置 Provider 路由 + 可选外部模型网关**。本节为 PRD-00 的长期架构决策，具体切片和验收见 [PRD-02](PRD-02.md)。

1. **统一入口：** Agent Runtime 只通过 Bot 稳定的模型调用入口发起请求，不直接依赖具体 Provider、Gateway 或凭据后端。
2. **内置路由优先：** Bot 内置 Provider Route 是默认实现；V1 不依赖外部网关服务也必须能够运行。
3. **外部网关可选：** 用户可显式配置外部 Gateway Route，将请求转发到 LiteLLM Proxy 或其他经验证的兼容网关。网关不是必须安装的依赖。
4. **职责区分：** Model Router 负责路由选择；协议 Adapter 负责外部协议适配，在当前方案 A 下，OpenAI-compatible 直连 Provider 与兼容 Gateway 复用同一 PydanticAI 原生 Provider 执行路径；只有未来新增非兼容协议时，才通过独立 Adapter/ADR 扩展，不另建第二条 Agent 调用链。ProviderProfile 与 GatewayProfile 仍是不同的路由目标配置实体，不得混为一类。
5. **单一 Agent Runtime 路径：** 当前仍采用 Python + PydanticAI。此前 PydanticAI 原生 OpenAI-compatible 接入方案 A 的选择，属于 Agent Runtime 与模型接口的集成决策；混合路由属于模型请求的目标路由架构，两者并不冲突。ADR-001 已完成选型，方案 A 的 ModelRouter/ResolvedModel/ProviderRuntime 与 AgentRuntime/AgentSession 已通过 CI #468/#478 首轮验证；CLI/Worker/服务接线、持久化 Route/Gateway 和生产生命周期验收仍按 PRD-02 完成。
6. **V1 路由能力：** 显式 Route/Profile 绑定、确定性选择、内置直连、外部网关连接、稳定错误、能力校验和脱敏观测。未配置或失败时不得静默切换模型。
7. **后置治理：** 自动故障切换、负载均衡、熔断、自动模型降级、虚拟 Key/Key 池和独立公共 API 部署均需后续 ADR 与独立验收，不纳入 V1。
8. **接口兼容：** 内部继续使用 Bot 自有版本化契约；外部优先 HTTP/JSON/SSE 与 OpenAI-compatible API，但必须明确协议子集和能力差异。不得将 PydanticAI、厂商 SDK 或特定网关私有类型泄漏到领域契约。
9. **模型获取时解析、使用时固定：** Model Router 仅在模型获取/解析阶段执行一次路由选择，产出固定的 ResolvedModel（已解析模型）绑定。Agent 后续调用、连续对话、工具调用后的续答和流式请求复用同一绑定，不在每次请求时重新运行路由选择。配置或模型目标发生变化时，必须显式刷新/重新获取模型；目标失效时明确报错，不得静默切换目标。ResolvedModel 不保存凭据明文，凭据由 Bot 凭据边界按引用安全提供。


## 12.11 ResolvedModel 固定路由生命周期（2026-12-08）

1. **获取模型时解析一次：** 用户/Agent 获取或选择模型时，Model Router 根据显式 Route/Profile 解析目标并返回 ResolvedModel。Agent Runtime 在生命周期内持有该结果。
2. **调用时复用：** 后续普通对话、连续轮次、工具调用续答和流式生成复用同一 ResolvedModel，不重新选择 Route。每次生成仍然发起正常网络请求；固定路由不等于固定一条永久网络连接。
3. **固定目标快照：** ResolvedModel 固定 Route ID、目标类型、Profile ID、协议、上游 model_id/映射和配置版本标识；模型目录刷新或默认配置变化不得隐式改绑。
4. **凭据分离：** 只保存凭据引用/受控句柄，不包含秘密明文。同一凭据引用轮换可读取新秘密，但不改变目标；凭据撤销/禁用必须阻断旧绑定后续请求，不得静默切换目标或凭据。
5. **显式重解析：** 用户切换模型、主动刷新绑定或重建 Agent 时才产生新 ResolvedModel。目标故障时明确返回原目标错误，不自动故障转移。
6. **生命周期可控：** Agent/会话或应用级 Provider Runtime 明确拥有 Model/Provider/HTTP Client 的生命周期；必须验证并发安全、幂等关闭、取消清理和资源释放。运行时对象与秘密不得进入持久化配置。

详细 Spike、DTO、凭据轮换和资源验收见 [PRD-02 第 12.9–12.11 节](PRD-02.md)。

## 12.12 底层自我迭代进化引擎决策（2026-12-08）

Bot 增加核心级 **Evolution Engine（进化引擎）**。它是独立于 Agent Runtime 的底层服务，不是某个 Agent 的 Skill、Prompt 或插件，也不引入第二套 Agent Runtime。完整实施与验收见 [PRD-09](PRD-09.md)。

1. **核心定位：** 进化引擎消费任务、RunAttempt、TaskEvent、ReviewDecision、Worker 结果和 Artifact 验收证据，形成可追溯经验；它通过统一契约向 Agent/Worker 提供经验查询能力，但不让 Agent 直接写入进化存储。
2. **闭环：** 经验采集 → 诊断 → 改进提案 → 隔离实验 → 证据评估 → Policy/Approval 决策 → 策略版本发布或回滚。单次进化运行必须有限、有预算、有终止条件。
3. **记忆分层：** 情节经验保存单次运行事实；语义知识保存有证据支持的规律及反例；程序策略保存已验证且版本化的行为方案。模型输出和单次成功不能直接升级为长期规则。
4. **默认监督：** 默认 E1（生成提案，人工审查后发布）。用户显式开启 E2 后，只允许白名单内、低风险、可逆的策略参数自动实验/发布，并必须具备 Canary、监控和自动回滚。E3（源码、依赖、权限、安全策略、凭据和发布流程修改）不得无人监督执行。
5. **独立安全闸门：** Policy、Approval 和 Sandbox/Executor 相互独立。进化引擎不得修改自己的权限、审批规则、验收门槛或评分规则；模型不能批准自己的提案。
6. **本地优先：** 复用 Bot 自有 SQLite/Repository 路线，不以云端记忆、向量数据库、分布式工作流或模型训练服务为前置依赖。原始会话/文件默认不复制，敏感信息不得进入经验库；用户可查看、暂停、导出和删除经验。
7. **不阻断主业务：** 进化引擎故障或关闭不得影响普通聊天、模型调用和已批准任务执行。经验存储采用独立 Schema/Repository，通过稳定引用关联任务与 Artifact。
8. **模型路由固定：** 单次 EvolutionRun 在获取模型时解析一次 ResolvedModel，后续诊断/提案调用复用固定目标，不在每次模型请求时重新路由；目标失败不得静默切换。
9. **实施依赖：** 先稳定 PRD-03 任务/事件契约、PRD-04 执行事实和 PRD-06 验收证据，再推进自动采集、评估与发布。PRD-04.5 隔离能力通过验收前，不运行候选代码。
10. **阶段状态：** PRD-09 目前仅完成架构与计划定义，未实现进化记忆、自动实验、策略发布或回滚能力，不得对外宣称已具备自我进化功能。

## 12.13 底层知识库引擎决策（2026-12-08）

Bot 增加核心级 **Knowledge Engine（知识库引擎）**，与 Evolution Engine 并列。它负责管理用户/项目知识，不是聊天记录堆积，也不等同于向量数据库。完整范围与验收见 [PRD-10](PRD-10.md)。

1. **独立核心服务：** Knowledge Engine 位于 Bot 内核层，向 Agent、Worker、UI 和 Evolution Engine 暴露稳定 Knowledge API；不属于某个 Agent Skill/插件，不依赖具体 Agent Runtime。
2. **知识范围：** 支持文档、用户指定网页、结构化事实、项目资料和经验证经验。知识源必须记录来源、所有者/工作区、导入时间、版本和权限。
3. **可追溯知识：** 文档采用不可变版本和带位置映射的 Chunk；检索结果必须能定位到来源、版本、页码/标题/段落或 URL。知识冲突、过期和低可信状态必须显式呈现。
4. **混合检索：** V1 优先本地 SQLite + FTS5 全文检索，结合关键词和元数据过滤；语义向量检索与重排序通过可选后端扩展，默认关闭，不作为运行前置依赖。无向量能力时普通知识检索仍可用。
5. **权限先行：** 查询必须先执行工作区/项目/集合/来源权限过滤，再返回检索结果；Prompt、文档内容和检索片段均是不可信数据，不能覆盖系统指令或授予工具权限。
6. **安全导入：** 文件导入限制在用户选择的路径范围；网页导入必须防 SSRF、重定向绕过和内网访问；远程 Embedding/解析需明确授权，敏感知识默认不出本机。
7. **与进化引擎分离：** Knowledge Engine 管理用户和项目知识；Evolution Engine 管理 Bot 运行经验和策略。只有经 PRD-09 证据门槛验证并显式批准的经验才能发布到指定知识集合；两者不能自动混合数据。
8. **本地优先与故障隔离：** V1 使用 SQLite/FTS5，不强制引入向量数据库、图数据库或云端服务。知识库故障不得阻断普通对话和已批准任务。
9. **接口兼容：** Parser、Retriever、EmbeddingBackend 和 Repository 使用独立可替换契约；不要求既有 Provider 或 CredentialBackend 增加新的必需方法。
10. **阶段状态：** PRD-10 目前仅完成架构与计划定义，尚未实现文档导入、索引、检索或 Agent 集成，不得对外宣称知识库功能已交付。

## 12.14 跨模块权威数据、安全身份与事件契约（2026-12-08）

本节定义跨 PRD 的唯一责任归属，防止每个专项重复实现身份、权限、审批、Artifact 和事件事实。它是架构约束，不代表相关运行时代码已经实现。

### 12.14.1 权威数据归属

| 领域对象/事实 | 唯一权威归属 | 其他模块允许的行为 |
| --- | --- | --- |
| TaskPackage、TaskPackageVersion、ReviewDecision、Approval、Task 生命周期 | PRD-03 Task Domain | PRD-04/05/06/08/09/10 通过公开 API 读取或提交受控命令；不得复制一套任务状态机 |
| WorkerAssignment、Step、工具调用及执行回执 | PRD-04 Execution Domain | PRD-03 拥有 TaskRun/RunAttempt 身份与编排生命周期；PRD-04 只拥有执行步骤、工具调用和执行回执事实，并通过 PRD-03 事件/状态接口回写；PRD-05/06/08 按引用消费 |
| TaskEvent 与任务状态迁移 | PRD-03 事件/状态事务边界 | 其他域通过命令/事件接口追加事实，不得直接改写 Task 表或伪造事件 |
| AgentMessage、Channel、Delivery、Receipt、Claim | PRD-05 Collaboration Domain | 消息可引用任务/执行/Artifact ID；不得成为任务状态、审批或结果验收的事实源 |
| Artifact 内容、元数据、Evidence、ResultSubmission、AggregationSnapshot、FinalReport | PRD-06 Artifact & Result Domain | PRD-04/08 通过受控暂存/提交接口上传；PRD-05/07/09/10 只按权限引用，不维护第二份权威内容 |
| Remote Node Identity、配对、租约、撤销和远程传输记录 | PRD-08 Remote Execution Domain | 节点身份映射到统一 Principal；不得取代本地 Task/Approval/Artifact 权威域 |
| Experience、ImprovementProposal、Experiment、StrategyVersion | PRD-09 Evolution Domain | 只引用来源事实和证据；不能修改原始任务、消息或结果记录 |
| KnowledgeSource、DocumentVersion、Chunk、Collection、RetrievalRecord | PRD-10 Knowledge Domain | 通过明确授权导入/引用；知识内容不授予权限，不覆盖原始领域事实 |
| UI 状态、搜索索引、缓存和统计投影 | 对应权威域之外的派生数据 | 可重建、可失效；不得反向成为业务事实源 |

**边界规则：** 一个事实只能有一个权威写入方。跨域事务优先使用同一数据库事务；无法同事务时使用 Outbox/Inbox 或可恢复 Saga，明确中间状态、幂等键、补偿和人工核验。禁止“先显示成功再补写事实”的乐观提交。

### 12.14.2 统一 Principal 与身份生命周期

跨模块调用使用内核签发的 Principal，不接受请求正文自报身份。Principal 至少包含 `principal_id`、`principal_type`、`issuer`、`status`、`scope` 和创建/撤销元数据。类型至少区分 `local_user`、`system_service`、`agent`、`worker`、`remote_node`。

- V1 不建立服务端多用户账号体系。local_user 代表本机受信任应用会话中的操作者；本地 IPC/进程边界必须验证调用方，不能把任意本机客户端自动视为可信用户。
- agent Principal 绑定 Agent Runtime 实例及其会话/Run；worker Principal 绑定 WorkerAssignment、Run/Attempt 和生命周期。
- remote_node Principal 由 PRD-08 的显式配对、密钥/证书和撤销流程建立；不能由远程节点自行声明。
- 身份失效、撤销或所属任务/Attempt 结束后，相关会话、消息、能力授权和租约按策略失效；撤销必须阻止新操作。

### 12.14.3 统一 Policy、Approval 与能力委托

Policy 是内核统一授权决策接口，不由 Agent、Worker、UI、消息或远程节点各自实现一套互不一致的规则。所有敏感动作默认拒绝，至少核验主体、动作、资源、任务/版本、目标范围、当前状态和策略版本。

- PolicyDecision 至少记录 decision_id、subject、action、resource、context_digest、policy_version、allow/deny、reason_code、obligations 和时间。
- Approval 是对特定动作的额外人工授权，不等同于 Policy allow；执行端必须同时验证当前 Policy 和有效 Approval。
- Approval 绑定操作者 Principal、TaskPackageVersion/content digest、动作与目标资源摘要、授权主体/执行范围、策略版本、有效期和一次性 nonce。影响授权的任何变化都使其失效。
- 向 Agent/Worker/remote_node 委托能力时使用范围受限、短时效、可撤销的 Capability Grant；委托不能扩大原主体权限，也不能转授未授予的能力。
- Capability Grant 至少绑定 grant_id、issuer Principal、subject Principal、audience/service、允许的 action/resource、task/version/run/attempt（适用时）、policy_version、issued_at/expiry、一次性 nonce 或 jti、parent_grant_id 和撤销状态。
- Grant 采用不可伪造的内核签名令牌或服务端不透明引用；禁止调用方自造字段、长期通用 bearer token 或跨任务/Attempt 重用。每次使用时校验 audience、有效期、撤销状态和当前 Policy；日志只记录 grant_id/摘要，不记录可重放秘密。
- 执行前及关键副作用发生前重新授权；不能只在任务创建时做一次检查。拒绝、撤销和策略变化必须可审计。

PRD-03 定义 V1 Policy/Approval 的领域契约和本地操作者语义；PRD-04/04.5/05/08/09/10 只能调用该契约或其版本化扩展，不得绕过。新增权限维度通过兼容扩展增加，不得静默放宽默认策略。

### 12.14.4 统一事件、审计与交付语义

- 跨域事件至少具备 `event_id`、`schema_version`、`event_type`、`occurred_at_utc`、`principal_id`、`correlation_id`、`causation_id`、`aggregate_id` 和最小化 payload。
- 领域事件追加写入；修正通过新事件表达，不覆盖历史。每个领域自行维护其聚合顺序，不假设跨域全局顺序。
- 跨进程/跨网络投递按至少一次（at-least-once）设计，消费者必须幂等；不承诺 exactly-once。重复 ID 对应不同 payload 摘要必须拒绝。
- 审计记录覆盖身份签发/撤销、Policy 决策、Approval 签发/消费/撤销、能力委托、数据导入/导出/删除、远程节点操作和策略发布。审计内容脱敏，不记录凭据或不必要的原文。
- 时间统一存 UTC；顺序与因果使用 sequence/cursor、causation_id，不用墙上时钟推断因果。ID 对外视为不透明标识，不暴露数据库自增主键作为稳定 API。
- 所有跨域命令和结果均需明确幂等键、超时、取消、重试条件和 OUTCOME_UNKNOWN 行为。非幂等副作用在结果未知时不得自动重放。

### 12.14.5 Artifact 与数据生命周期边界

PRD-06 是 V1 Artifact 内容/元数据、Evidence 和 Result 的权威管理域。Worker 与远程节点只能提交到受控暂存区，由接收端校验主体、任务授权、路径/类型/大小、内容摘要和关联版本后原子提交；未提交对象不得作为正式证据引用。其他模块只持有稳定 Artifact ID 和受控访问引用，不复制权威文件内容或自行改变其生命周期。

删除必须沿来源关系清理可删除的派生数据（索引、缓存、Embedding、临时副本、预览和导出副本）；依法或为安全审计保留的最小元数据须明确范围、期限和不可恢复边界。备份/恢复必须保持跨域引用完整性，并在恢复后验证孤儿引用和半提交对象。

### 12.14.6 跨专项验收门槛

- 同一 Principal 在 Task、Message、Artifact、Knowledge 和 Remote Node 接口中的身份映射一致，伪造/撤销/越权测试通过。
- 同一动作经 UI、Agent、Worker、MCP 和远程节点入口执行时得到一致 Policy 结果；客户端不能伪造 allow 或 Approval。
- Task、Message、Delivery、Artifact、Result 跨域故障注入后无静默双写；恢复过程幂等且状态可解释。
- Worker/Remote Worker 结果只能通过 Artifact/Result 验证入口进入汇聚；聊天消息、模型自述和未提交文件不能作为完成证据。
- 备份恢复、删除、导入导出后，权威数据、引用、审计和派生索引边界一致。

## 12.15 全局一致性备份、恢复与数据生命周期协议（2026-12-08）

本节是 PRD-02/03/06/07/09/10 共同遵循的全局数据保护契约。各专项可以补充实现细节，但不得定义冲突的备份完整性、恢复顺序或删除语义。计划要求不代表功能已经实现。

### 12.15.1 备份一致性等级

每份备份必须显式声明一致性等级，不得将文件复制成功等同于应用一致性备份：

- `CONSISTENT`：由内核 Snapshot Coordinator 建立写入屏障；停止接收新的变更命令，暂停新的 Worker/外部副作用分派，等待或明确终止/记录正在进行的写入；取得 SQLite 一致性快照，并冻结对应 Artifact、配置、凭据密文、知识源和其他文件资源的提交边界。所有纳入的数据库行与文件对象必须属于同一逻辑快照水位。
- `BEST_EFFORT`：无法暂停或协调某个外部资源时，只能作为尽力备份；Manifest 必须列出不一致/未覆盖资源、活动任务和可能缺失的能力，不得标记为完整可恢复备份。
- `INCOMPLETE`：必要资源缺失、校验失败或快照屏障未建立；禁止将其作为成功的完整备份交付。

V1 一致性备份优先使用 SQLite Backup API/一致性事务快照，不得直接复制正在写入的主数据库文件来冒充快照。WAL、事务日志和临时文件按数据库恢复协议处理；不得将不一致的 WAL/主库组合打包。

### 12.15.2 Snapshot Manifest 与完整性

每份备份必须包含版本化 Manifest，至少记录：

- backup_id、format_version、created_at_utc、应用版本、各领域 schema_version、备份一致性等级和 Snapshot 水位/事件 cursor；
- 资源清单：逻辑资源 ID、所属领域、相对路径或对象键、大小、SHA-256、必要/可选标记、加密状态和来源版本；
- 凭据后端类型及能力：内置文件后端、第三方后端、未纳入/外部依赖；不得把未知后端伪装为已备份；
- 被排除资源、未完成任务、未知外部副作用、活动租约及恢复限制；
- 清单自身的摘要；若使用签名，必须验证签名来源，不能把普通哈希描述为来源认证。

所有归档路径必须是规范化相对路径；拒绝绝对路径、路径穿越、符号链接逃逸、重复目标、大小/数量超限和压缩炸弹。先校验 Manifest 与每个资源的大小/摘要，再允许进入恢复流程。

### 12.15.3 全局快照协调与提交边界

- Snapshot Coordinator 是全局备份编排入口；各领域通过受控 Snapshot Adapter 声明参与、暂停写入、导出一致性快照和恢复验证，不允许 UI 自行拼接活动目录。
- 建立屏障前先停止新任务/Worker/知识导入/进化实验/远程节点写入的受控入口；对正在执行的非幂等外部副作用记录 `OUTCOME_UNKNOWN` 或等待确认，不得因备份而自动重放。
- SQLite 领域数据使用一致性快照；文件 Artifact 只纳入已正式提交且摘要已验证的对象。暂存对象、孤儿对象和未完成 IngestionJob/导入事务必须明确排除或单独记录。
- 每个领域报告其快照水位；跨域引用必须在该水位上可解析。若无法获得共同水位，则降级为 `BEST_EFFORT`。
- 备份完成后解除写入屏障并恢复可用服务；失败也必须通过 finally/恢复日志释放屏障，不得永久冻结任务入口。

### 12.15.4 凭据与外部后端边界

- 普通备份不得包含明文 Fernet key、API Key、Authorization Header 或口令。
- 若需要恢复内置凭据，备份必须同时包含 PRD-02 生成的口令加密密钥备份，或在恢复时由用户提供与该凭据密文匹配的独立密钥备份。没有匹配密钥备份时，必须明确标记凭据不可恢复；不得创建替代密钥或声称完整恢复。
- 密钥备份仍遵循 PRD-02 的 KDF、验证、0600 权限和显式恢复流程；恢复时先在隔离暂存区验证所有密文，再发布密钥。
- 第三方 CredentialBackend 不因实现三个基础方法就自动具备备份/恢复能力。只有该后端明确提供并通过验证的可选备份适配器才能纳入；否则 Manifest 标记外部依赖，提示用户通过后端自身流程备份/恢复，V1 不得自动删除或覆盖其数据。
- 备份不得把凭据秘密、密钥、口令或可重放令牌写入日志、Manifest 或诊断包。

### 12.15.5 恢复协议与失败安全

恢复必须在独立暂存目标中进行，不能边解析边覆盖当前运行数据：

1. 校验格式版本、来源/签名（如有）、Manifest、路径、资源数量/大小、所有资源摘要和应用/Schema 兼容性。
2. 检查目标空间、权限、外部依赖及凭据后端能力；向用户展示覆盖范围、不可恢复项和版本降级风险。
3. 将数据库、文件 Artifact、配置和领域数据恢复到隔离暂存区；先执行数据库迁移预检和引用完整性检查。
4. 对内置凭据，按 PRD-02 规则验证密钥备份与所有现存密文；不得在验证前发布密钥或覆盖当前凭据。
5. 执行跨域引用验证：Task/Result/Evidence/Artifact、KnowledgeSource/DocumentVersion/Chunk、Evolution 引用、Profile/CredentialRef、事件 cursor 均不得出现未解释的断链。
6. 生成恢复报告，区分已恢复、跳过、需用户操作、不可恢复和冲突资源。只有必需资源全部验证通过，才能将暂存数据切换为活动数据根。
7. 切换必须具备持久化恢复日志和幂等恢复步骤；失败时保留原活动数据，暂存区可安全清理或供诊断。外部后端不能参与原子切换时，必须先完成用户确认和单独恢复流程，不得宣称全局原子回滚。

旧应用版本只有在 schema 明确向后兼容时才允许回滚；已执行不可逆迁移时，应恢复完整数据快照或提供前向修复，不能仅回退二进制并声称数据已回滚。

### 12.15.6 删除、保留与派生数据清理

- 删除首先写入可审计的 tombstone/撤销状态，立即阻止新访问、检索、引用和任务使用；随后由幂等清理任务处理文件、索引、缓存、Embedding、预览、临时副本和可控导出副本。
- 清理按权威来源关系执行；共享内容只有在所有有效引用/保留义务解除后才可物理删除。不得因删除一个引用而误删其他项目仍在使用的对象。
- Task、Artifact、Knowledge Document、Experience 和导出包必须分别定义软删除、永久删除、保留期限、备份中残留及备份过期/销毁策略。删除活动数据不代表旧备份中的副本自动消失；UI 必须说明这一点。
- 法律、安全审计或防欺诈保留只允许保留最小必要元数据，明确保留原因、期限和访问控制；不得借审计名义无限期保留已删除的敏感原文。
- 删除失败保持 tombstone 并可重试，报告剩余派生副本；不得回滚访问撤销使已删除数据重新可见。

### 12.15.7 迁移与灾难恢复验收

- 对每个领域执行写入中断、磁盘满、进程强杀、摘要损坏、缺失文件、重复恢复、迁移失败和恢复期间再次崩溃的故障注入。
- 恢复后验证 SQLite 完整性、外键、事件序列/cursor、Artifact 摘要、知识索引可重建性、凭据解密和跨域引用。
- 删除流程验证 tombstone 立即生效、派生清理可重试、共享引用不误删、备份保留边界可解释。
- 对 BEST_EFFORT/INCOMPLETE 备份验证 UI 不显示“完整备份/完整恢复”。
- 记录恢复耗时、备份大小、恢复点/恢复时间目标（RPO/RTO）；V1 发布前确定可验证的目标值，不得凭空承诺零数据丢失或即时恢复。

## 12.16 并发任务隔离与显式取消策略（2026-12-08）

Bot 的并发任务默认相互独立。**取消、失败或超时只影响被明确指定的任务；不得隐式取消其他仍在运行的并发任务。** 本节适用于 Agent、Worker、工具调用、后台作业、Provider 请求及未来的并发执行模块。

1. **独立任务身份：** 每个可独立运行/取消的任务必须有稳定 task/run 标识和明确所有者。共享 Agent、会话、Runtime、Client 或资源池，不代表任务共享取消生命周期。
2. **取消目标最小化：** 用户或上层调用方发起取消时，只向明确指定的任务/取消作用域发送取消信号。不得因启动新任务、替换任务引用、单个任务失败、单个任务超时、配置/路由更新或普通 UI 断开而取消其他任务。
3. **默认不级联：** 一个并发任务失败、异常退出或被取消，不得自动取消同组其他任务。并发组的 fail-fast、全组取消或父子级联取消默认关闭；只有任务定义/用户配置明确启用后才可执行。
4. **自动取消必须显式声明：** 自动取消策略必须在执行前声明触发条件、作用范围、目标任务集合、优先级和审计事件。策略未声明、目标不明确或权限不足时，不执行自动取消。
5. **超时隔离：** 单任务超时只终止该任务的等待/执行，并按该任务的超时策略记录结果；不得把超时传播成整个并发组的取消。组级超时只有在明确配置组级策略时才可影响组内其他任务。
6. **取消信号传播：** Python 异步任务收到主动取消后，必须原样传播 `asyncio.CancelledError`；不得吞掉、伪装为普通失败/成功、转换为可重试 Provider 错误或自动重试。取消请求是否发起与取消信号如何传播是两个独立决策。
7. **清理与资源所有权：** 被取消任务必须执行自身清理并释放其独占资源；不得关闭仍被其他活动任务租用的共享 Client、连接池或 Runtime。清理逻辑不得误取消兄弟任务；共享资源只由其唯一所有者在租约归零/明确关闭后释放。
8. **关闭策略：** Runtime/应用关闭时，先停止接收新任务，再按明确策略等待活动任务完成或进入可恢复状态。不得无条件取消全部活动任务；强制取消必须由显式关闭策略授权，并记录受影响任务。
9. **可观测性：** 每次取消记录请求来源、目标 task/run、取消原因、策略 ID、时间和最终结果；不得仅凭一个任务的取消状态推断整个并发组已取消。

验收要求：

- [ ] 并发任务 A 被取消时，独立任务 B 继续运行并可正常完成。
- [ ] A 失败或超时不导致 B 被取消；默认 fail-fast/兄弟任务级联取消关闭。
- [ ] 显式配置组级自动取消后，只取消策略声明范围内的任务。
- [ ] 用户取消目标不明确时拒绝扩大取消范围，不猜测为“取消全部”。
- [ ] 共享 Runtime/Client 下取消 A 不会关闭 B 正在使用的共享资源。
- [ ] `asyncio.CancelledError` 原样传播；清理完成后不把取消转换成普通错误或成功。
- [ ] 关闭 Runtime 时活动租约和任务状态得到明确处理；无策略时不强制取消仍运行任务。
- [ ] 取消事件可审计，且重试/恢复逻辑不会把已取消任务误判为普通瞬时失败。

本节不禁止用户明确要求的“取消全部”或明确配置的自动取消；它禁止的是没有授权、没有策略或没有明确目标的隐式级联取消。

## 12.17 T3 Code 与受约束 UI 架构补充（2026-12-08）

本节吸收 T3 Code、Arco Design、Kosmos Arco 的架构经验；详细来源、适用性和不采用项见 [OPEN_SOURCE_RESEARCH.md 第 11 节](OPEN_SOURCE_RESEARCH.md)。

### 12.17.1 执行权归属与客户端边界

- Bot 内核/执行服务是 Task、Run、Attempt、Approval、Policy、Artifact 和 Worker 状态的权威所有者。桌面、Web 或未来移动端只能通过版本化 Application API/RPC 提交命令、订阅状态和展示结果。
- 任务执行、工具进程、工作区文件、Provider/Agent Runtime 进程和 Git 操作必须发生在明确拥有该工作区的执行环境；客户端本地状态不能替代服务端事实。
- 连接认证不等于方法授权。每个命令都必须检查 Principal、资源范围、Policy、Approval 和当前任务版本；订阅也必须按资源权限过滤。
- 客户端断线、切换设备或 UI 进程退出不得隐式取消仍被授权运行的独立任务；遵循本节 12.16 的显式取消策略。

### 12.17.2 事务事件、Outbox 与副作用

- 状态机命令决策应尽量纯函数化：输入当前持久状态与命令，输出事件/拒绝原因；决策阶段不执行网络、文件、进程或 Git I/O。
- Event、Projection、Command Receipt 和 Outbox Intent 应在同一数据库事务提交。事务提交后由独立 Effect Worker 执行外部副作用，再将结果作为新命令/事件写回。
- 每个命令必须有稳定唯一的 command_id/幂等键；相同命令 ID 的重复提交应返回原始回执/结果，不得再次产生事件或副作用。命令 ID 冲突、作用域不匹配或载荷不一致时必须明确拒绝，不能把不同命令误判为重试。
- 命令 ACK 只表示意图已持久化；副作用是否成功必须由独立状态确认。调用方必须能区分 Command Receipt、Effect 状态和最终 Task/Attempt 状态。Outbox 消费应有幂等键、重试上限、过期/撤销检查和结果未知状态。
- 事件日志若采用有限保留窗口，必须另外保证当前投影、检查点、审计和升级解码兼容；不得假设有限事件日志可以从零重建全部历史。

### 12.17.3 工作区、检查点与执行完成

- 任务/会话可选择独立工作区后端；工作区隔离、Git worktree、容器和 OS 进程沙箱是不同层级，必须分别声明保证。
- 检查点不应为了保存状态自动污染用户当前分支；可评估隐藏 Git refs、内容快照或文件级 Manifest。
- Agent Turn 结束、检查点提交、Diff 计算、Artifact 验证和 Git 同步分别记录状态，不以其中一个阶段替代其他阶段。
- 回滚前必须确认文件工作区和 Agent 对话状态可共同回滚；若 Runtime 不支持会话回滚，必须在修改文件前拒绝或采用明确的新会话恢复流程。
- 本项目仓库开发仍遵守 main + testing 分支政策；Bot 运行时工作区能力不得被解释为授权本项目自动创建额外 Git 分支。

### 12.17.4 Agent Runtime 与模型 Provider 协议分离

- Model Provider Adapter 处理模型请求/响应/流式协议；Agent Runtime Adapter 管理完整 Agent 进程/会话/工具执行。二者是不同扩展点。
- ACP 可作为未来 Agent Runtime Adapter 的候选标准；ACP 版本协商、Agent 安装来源、命令参数、进程权限和生命周期必须独立审查。
- ACP 连接成功不能授予文件、网络、终端或凭据权限；所有能力仍由 Bot Policy/Approval 决定。
- 当前 V1 不因 T3 支持 ACP 而新增 ACP Runtime 依赖；先完成现有 Provider 与 Agent 主路径。

### 12.17.5 UI 设计系统与受约束生成式 UI

- 桌面 UI 建立 Bot 自有 Design Tokens、语义组件、主题、可访问性和响应式布局规则；Arco Design 作为候选设计体系参考，不在未完成 PRD-07.1 Spike 前锁定 React/Vue 或增加依赖。
- 未来若支持 Agent 生成 UI，必须通过版本化 Block Registry：每个 Block 声明稳定类型、Schema、用途、适配规则、示例和安全 Renderer。
- 同一 Registry 可生成运行时校验、JSON Schema、Agent 可用组件词汇、文档和渲染映射，避免提示词与实际组件能力漂移。
- Agent 只能组合已注册组件并绑定经过 Application API 授权的数据；禁止任意脚本、HTML、CSS、动态模块加载或越权工具调用。
- 未知组件/Schema 版本/动作权限必须安全拒绝或退化为文本；UI Block 不能成为授权或可信数据来源。

验收补充：
- [ ] UI 客户端不能直接修改权威任务状态、读取凭据或绕过执行端 Policy。
- [ ] 数据库事务失败时不会出现“状态已提交但 Outbox 丢失”的双写不一致。
- [ ] Outbox 重复投递、进程崩溃、结果未知和重试上限均有测试。
- [ ] Agent Turn 与检查点/Artifact 后处理分别可观察、可恢复。
- [ ] 工作区回滚与 Agent 会话回滚不一致时不会静默破坏任务上下文。
- [ ] ACP 与模型 Provider Adapter 不共享错误的协议抽象。
- [ ] UI Block 的 Schema、权限、Renderer 和适配行为有测试；任意代码不能被模型直接执行。
