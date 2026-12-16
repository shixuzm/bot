# PRD-02：Provider 接入与本地凭据存储实施计划

> **状态（2026-12-16）：** PRD-02.1 内部契约审查已完成；PRD-02.2 不可变 Adapter Registry 已实现并通过 CI。PRD-02.3-A 已通过 Spike，并由 ADR-001 选定 PydanticAI 原生 OpenAI-compatible Model/Provider 作为唯一 Agent 模型执行主路径。CI #441/#468/#478/#517 验证 Profile/凭据注入、固定 Route/ResolvedModel、Provider Runtime 租约及 AgentRuntime/AgentSession 基础执行；CI #509 验证共享 Client 关闭失败后的资源保留与重试清理；CI #532 验证 Profile 目标切换期间的 API Key 目标绑定；CI #543 验证 DNS 解析结果校验与 IP 固定连接、DNS rebinding 拦截、私网显式授权、HTTP 公网拒绝和环境代理隔离；CI #562/#564 验证 SQLite 多轮 Conversation 持久化、应用重启恢复、流式排队历史一致性、工具异常/取消的部分历史保存（131 项测试）；CI #566 验证 HTTP scheme 大小写处理；CI #569 验证 IPv4-mapped、IPv6 ULA、NAT64/6to4/Teredo 及其他特殊地址拒绝（135 项测试），边界检查、MCP 自检、依赖漏洞审计及许可证清单生成/上传全部通过。尚未完成：CLI/Worker/服务入口接线、GatewayProfile 与持久化目标类型、结构化输出/真实业务工具、模型目录与能力解析、额度查询、Provider 网络策略 UI、响应体/流事件资源上限、完整高并发/故障注入验收。本地加密凭据存储与 ConfigRepository 的跨资源一致性边界仍按本计划专项验收。
> **前置基线：** PRD-01 已完成。
> **内部存储边界：** 本地加密 Profile、凭据后端与远程缓存纳入 PRD-02 统一验收范围。
> **产品需求：** [项目总 PRD](PRD.md)。
> **架构决策：** [PRD-00](PRD-00.md)；[ADR-001：PydanticAI 原生 Provider 主路径](ADR-001-pydanticai-native-provider.md)。

PRD-02 是项目阶段编号，不代表必须创建 GitHub Pull Request。正式开发按项目规则直接进入 `main`。

## 1. 当前实现状态与下一步

| 子项 | 当前状态 | 下一步验收重点 |
| --- | --- | --- |
| PRD-02.1 内部契约 | 契约字段、默认值、流事件、凭据安全及依赖边界审查完成；对应 CI 全部通过 | 静态契约基线可接受；Agent/Provider/HTTP Client 生命周期按 ADR-001 的原生 Provider 路径与 02.3-A 后续生产验收继续验证，不重新开启方案 Spike，也不并行维护第二调用路径 |
| 本地 Profile/凭据存储 | 原子持久性、事务恢复、线程/多进程并发、失败关闭、口令加密密钥备份/恢复及崩溃可恢复密钥轮换均已实现并通过 CI | 外部 CredentialBackend 与 Profile 元数据的崩溃级跨资源恢复仍是明确限制；缓存隔离和迁移审查待完成 |
| PRD-02.2 Adapter Registry | 已实现并通过 CI | 不可变启动期映射；重复注册拒绝、未知协议明确异常、协议字符串兼容查找、并发只读安全；实际 Agent 模型调用由 02.3-A 原生 Provider 路径执行，不再把自定义 Adapter 作为必经路径 |
| PRD-02.3-A 原生 Provider 集成与生产验收 | 方案 A 已由 ADR-001 选定；Profile/凭据 CI #441、Router/ResolvedModel/ProviderRuntime CI #468、AgentRuntime/AgentSession CI #478、Provider 凭据目标绑定 CI #532、多轮 Conversation SQLite 持久化 CI #562/#564 均通过 | 完成 CLI/Worker/服务启动入口接线、持久化 Route/Gateway 目标、结构化输出、真实业务工具、模型目录/能力解析、额度查询及高并发/关闭故障注入回归；方案 B 不启动，除非新 ADR 证明必要 |
| PRD-02.3-B 自定义 Model/Adapter 桥接 | 不启动；ADR-001 已选方案 A | 仅当方案 A 被可重复测试证明无法满足明确且不可规避的协议/安全要求时，另立 ADR 评估；不得并行或自动回退 |
| PRD-02.4 Router/Factory/ResolvedModel | `ModelRoute`/`ModelRouter`/不可变 `ResolvedModel`、`ProviderRuntime` 与 `AgentRuntime/AgentSession` 已初步实现；CI #468/#478 通过 | 完成 CLI/Worker/服务入口集成、Route 持久化、Gateway 目标类型、能力快照与完整 Agent 生命周期验收；配置变更需显式重新解析 |
| PRD-02.5/02.6 Catalog 与 Capability | 未实现 | 可选目录、手动模型、UNKNOWN 状态、来源优先级、缓存与用户覆盖 |
| PRD-02.7 DeepSeek 额度状态 | 未实现 | 只读官方额度接口、手动刷新、字段真实性和缓存失败策略 |
| PRD-02.8 总体验收 | 未开始 | 完整测试、文档、CI 和无阻断级审查 |

Registry 已按 PRD-02.2 实现并通过测试；不得提前创建空 Factory/具体 Adapter/Catalog 文件。02.3-A 的主路径决策门已通过，后续按该原生 Provider 路径的生产验收项推进；02.3-B 自定义 Model/Adapter 桥接保持不启动，除非新 ADR 证明方案 A 无法满足明确且不可规避的要求。

## 2. 目标与成功结果

建立厂商中立、可扩展、可测试的模型接入与混合路由层：Bot 内置路由可独立运行，外部模型网关可作为可选上游接入。Agent 通过统一内部模型接口调用服务，不直接处理厂商协议、SDK 类型或凭据明文。

PRD-02 完成后应具备：

- 可按 Profile 选择协议并创建统一模型客户端。
- 可通过 Registry 注册和查找协议 Adapter。
- 首期可调用 OpenAI Chat Completions 兼容服务，支持普通请求和流式响应。
- 支持自定义 Base URL、模型 ID、API Key、请求 Header 和超时。
- 可选获取模型目录；目录不可用时仍可手动配置模型。
- 统一模型元数据和能力状态，并保留字段来源。
- 本地 Profile 元数据、加密 Key/Header、凭据后端抽象和远程缓存边界纳入本阶段验收。
- 对明确提供官方额度查询接口的 Provider 提供只读状态查询；首个目标为 DeepSeek，不扩展为计费或成本管理。
- 有独立 Mock 服务端契约测试、错误测试和 CI。

## 3. 外部接口兼容性原则

核心原则：

**内部接口统一，外部接口优先采用兼容性强的开放协议；厂商专有协议通过独立 Adapter 接入。**

| 领域 | 首选方案 | 实施约束 |
| --- | --- | --- |
| 传输 | HTTP/HTTPS | 不绑定单一云厂商 |
| 数据格式 | JSON | 内部映射到自有类型 |
| 流式传输 | SSE（协议适用时） | 解析逻辑隔离在 Adapter |
| 认证 | Bearer Token | 允许额外自定义 Header |
| 首期模型调用 | OpenAI Chat Completions 兼容接口 | 不假定所有兼容服务行为完全一致 |
| 模型目录 | `/v1/models` 等兼容端点 | 可选；不是调用模型的前置条件 |
| 扩展 | Adapter + Registry | 新协议不得侵入 Agent 核心 |

### 3.1 兼容性边界

“OpenAI 兼容”只说明请求/响应具有一定格式兼容性，不代表工具调用、图片输入、推理参数、流式事件和错误格式完全一致。

- 通过能力声明和契约测试识别实际支持范围。
- 不支持的参数必须按明确策略拒绝或安全省略，不能伪造成功。
- 未知能力保持 UNKNOWN，不根据模型名称猜测。
- Bot 领域层和 Agent 业务逻辑不直接依赖厂商 SDK。
- 已选方案 A 允许 PydanticAI 的受控 OpenAI-compatible Provider 在模型执行边界内使用 OpenAI SDK；不得再创建 Agent 业务层直连 SDK 的旁路。
- 只有协议语义确实无法由受控原生 Provider 满足时，才评估独立 Adapter/自定义 Model，并记录 ADR。
- 服务商 API 变更应尽可能限制在对应 Adapter。

## 4. 领域对象与职责

| 组件 | 职责 | 不负责 |
| --- | --- | --- |
| ProviderProfile | 服务入口、协议、Base URL、默认模型、请求设置和凭据引用 | 保存明文密钥 |
| Protocol | 外部协议标识 | 表示厂商身份 |
| Protocol Adapter | 按外部协议构造请求、解析响应/流、归一化错误；相同协议可供直连 Provider 与 Gateway 共用 | 路由选择、任务调度 |
| AdapterRegistry | 按协议标识注册和查找 Adapter，处理重复注册与未知协议 | 管理 Route/Profile 持久化 |
| ModelRouter | 在模型获取阶段解析显式 Route，产生固定 ResolvedModel | 不代理每次生成请求，不做 V1 自动故障转移 |
| Provider/Model Factory / Runtime | `bot.integrations.pydantic_ai_runtime.ProviderRuntime.acquire(ResolvedModel)` 创建 PydanticAI Model、注入受控凭据回调并管理 Client 池/租约 | 不把 SDK 类型泄漏到 Agent 业务层或 `providers` 契约层；不做每轮重新路由 |
| ModelCatalog | 获取、规范化模型目录 | 推测模型能力 |
| ModelMetadata | 内部统一模型描述 | 绑定某一家 SDK 类型 |
| CapabilityResolver | 合并能力来源和用户覆盖 | 将 UNKNOWN 自动转成支持 |
| Agent Model Interface | 已由 [ADR-001](ADR-001-pydanticai-native-provider.md) 选定 PydanticAI 原生 Model/Provider（方案 A）；Bot Router/Factory/ResolvedModel 负责固定目标、Profile 与受控凭据引用；Bot ModelClient 不作为 Agent 的必经调用层 | Agent 只使用一个由 Bot 创建和管理的 PydanticAI Model；不得在业务层直连 SDK、读取凭据或自行判断外部协议 |

凭据通过独立 CredentialBackend/Secret Provider 抽象读取。PRD-02 不应把密钥明文放进普通 Profile 序列化、模型元数据、日志或异常文本。

## 5. 统一接口设计要求（PRD-02.1）

交付：

- Provider Profile、默认模型和协议标识的边界定义。
- 运行时 `ProviderCredentials` 凭据契约；Profile 元数据不承载明文秘密。
- Adapter 抽象接口。
- 内部统一模型调用接口。
- 普通响应与流式响应的统一契约。
- 默认 OpenAI Chat 请求、响应和流式事件归一化；不接入其他协议出站翻译。
- Model Metadata、Capability 状态和来源模型。
- 统一异常类型、类型标注和接口文档。
- 与现有 PRD-01 临时配置及 PRD-02 本地凭据仓库接口的兼容性映射。

建议错误分类：

- ProviderNotFoundError
- UnsupportedProtocolError
- InvalidConfigurationError
- MissingCredentialError
- AuthenticationError
- ProviderConnectionError
- RequestTimeoutError
- ModelNotFoundError
- ModelCatalogError
- ProviderResponseError
- StreamInterruptedError

验收：

- Profile、Protocol、Adapter、Registry、Factory 职责分离。
- 核心接口具备完整类型标注和文档。
- 无循环依赖。
- 内部接口不暴露厂商 SDK 类型。
- 敏感字段不会被普通模型序列化、`repr` 或日志意外输出。
- `ProviderCredentials.api_key` 保留非控制字符内容，不改写厂商密钥；拒绝 ASCII C0 控制字符和 DEL，且校验异常不得回显密钥。自定义 Header 名称必须符合 Token 格式并拒绝大小写重复，Header 值拒绝 CR/LF。 `ProviderCredentials` 实例创建后不可变；`headers` 保持 dict 兼容性，但禁止就地修改。
- 默认模型 ID 必须对应 Profile 已配置模型；非法值在构造阶段拒绝。
- 默认兼容层接受 OpenAI 风格 `model` 别名；非默认协议返回 `UnsupportedProtocolError`。
- 普通响应和流式响应都有明确结束、错误和取消语义。

### 5.1 当前内部请求与流事件约束（PRD-02.1）

- `ModelRequest.model_id` 去除首尾空格后不能为空；`messages` 至少包含一条消息。
- 当前消息角色限定为 `system`、`user`、`assistant`、`tool`；消息内容当前仅为字符串。
- `temperature` 可省略，显式的 `0` 必须保留；取值范围为 0 至 2（含边界）。
- `max_tokens` 可省略；显式值必须为严格正整数，不接受布尔值。
- 流事件顺序为 `start -> (text_delta | usage)* -> (end | error)`；必须且只能有一个起始事件和一个终态事件。
- `usage` 事件必须携带用量；`error` 事件必须携带稳定、非敏感的 snake_case 错误码（长度不超过 64）。终态之后禁止继续发送事件。
- `error_message` 仅为旧调用方兼容输入，必须从 repr、所有普通序列化结果和对外事件载荷中排除；归一化层只根据受控错误码生成固定安全摘要，未知错误码使用通用摘要，不得回显上游异常文本。
- 底层异常、HTTP 响应正文、Authorization、API Key 和自定义敏感 Header 不得进入错误码、错误摘要、流事件、日志或测试快照；构造/校验异常也必须隐藏输入值。
- 错误码与安全摘要的映射必须有单元测试，至少使用带有假 API Key 和 Authorization 值的异常文本验证 repr、model_dump、JSON 序列化及归一化载荷均无泄漏。
- 调用方取消使用 Python `asyncio.CancelledError` 传播，不伪装成服务端 `end` 或 `error`；未来 Adapter 必须在清理路径关闭底层响应流。
- 工具调用结构和多模态 content parts 暂不实现。后续应以可选结构化字段扩展消息契约，保持现有字符串 content 的兼容性；不得把厂商 SDK 对象直接放入内部契约。

- PRD-02.1 不解析多模态消息部件、工具调用结构或其他协议专有事件。
- 明确 PRD-02 CredentialBackend/ConfigRepository 如何接入，不将存储实现耦合到 Adapter。


### 5.2 旧配置与新 Provider 架构映射及迁移边界（PRD-02.1）

本节记录现有代码到正式 Provider 架构的映射。它是架构边界与迁移规则，不代表自动迁移工具或正式模型调用链路已经实现。

| 现有配置/组件 | 正式架构映射 | 迁移与兼容边界 |
| --- | --- | --- |
| PRD-01 历史 `python/src/config.py`；当前代码为 `bot.core.config.settings`（`python/src/bot/core/config/settings.py`） | 仅作为单组环境变量读取与 CLI/开发自检兜底 | 不作为 Provider Registry、路由或运行时凭据存储；不得让 Agent Runtime 长期依赖该全局 Settings 单例 |
| `OPENAI_BASE_URL` | 目标 `ProviderProfile.base_url` | 只有在显式迁移并通过 URL 校验后才写入 Profile；为空时不得猜测自定义网关地址 |
| `OPENAI_MODEL` | 对应 Profile 的 `ModelMeta.model_id`，并在该模型确实存在于 Profile 时设置 `default_model_id` | 空值不创建虚构模型；模型 ID 保留为服务端原始标识，不根据名称推测协议或能力 |
| `OPENAI_API_KEY` | 运行时 `ProviderCredentials.api_key`；持久化时交由 `CredentialBackend`，命名空间为 Profile 的 `id`、键名为 `api_key` | 不写入 `ProviderProfile`、`ModelMeta`、普通配置 JSON、日志或错误文本 |
| `ANTHROPIC_API_KEY` / `ANTHROPIC_MODEL` | 当前仅是历史/预留环境变量 | `ANTHROPIC_MESSAGES` 枚举值不代表已有可用 Adapter；在对应协议实现和验收前不得自动迁移为可运行 Provider |
| `APP_ENV` / `LOG_LEVEL` | 应用级运行环境与日志设置 | 不属于 Provider Profile 或模型元数据 |
| `ProviderProfile` | 服务入口、协议、Base URL、模型列表、默认模型、启用状态和非敏感说明 | Profile 只保存非秘密元数据；`id` 是当前内置凭据后端使用的稳定命名空间标识，不新增明文凭据字段 |
| `ModelMeta` | Profile 内的模型 ID、展示信息、上下文/输出限制和能力状态/来源 | 未知能力保持 `UNKNOWN`；不因 Provider 名称或模型名称猜测能力 |
| `ProviderCredentials` | Adapter 创建/调用模型客户端时使用的短生命周期运行时秘密容器 | 从凭据后端显式读取；不挂载到 Profile，不作为普通持久化 DTO |
| `CredentialBackend` | 以 `get_secret`、`set_secret`、`delete_secret` 提供的秘密存取抽象 | 三个既有方法签名保持稳定；第三方后端不被强制增加事务、锁或快照方法 |
| `ConfigRepository` | Profile CRUD、凭据读写协调、加密文件后端、密钥恢复/轮换和远程缓存管理 | 新调用方使用 `save_profile(..., credentials=...)` 与 `get_credentials(profile_id)`；旧 `api_key` 参数和 `get_api_key`/ `get_headers` 仅保留兼容，不作为新代码首选 |
| `ProviderAdapter` / `ModelClient` | 协议适配与 Agent 统一模型调用边界 | Adapter 接收已解析的 Profile 和运行时凭据；不得直接读取 `.env`、Settings、ConfigRepository 或具体存储文件 |

#### 迁移规则

1. 当前 `settings.py` 和 `hello_agent.py` 是 PRD-01 遗留的开发兜底/自检路径；`hello_agent.py` 现在只读取旧 Settings 并报告配置状态，不创建 SDK Client，也不发送模型请求。
2. 启动时不得自动把 `.env` 导入 Profile、覆盖已有 Profile、删除 `.env` 或将其秘密复制到其他位置。迁移必须是明确、可审查、可重复验证的用户主动操作。
3. 未来执行显式迁移时，先校验协议、Base URL、模型 ID 和凭据，再通过 `ConfigRepository` 创建/更新 Profile 并写入凭据；不得把 API Key 写入 Profile，也不得在失败后报告迁移成功。
4. 未配置模型时不创建默认模型；未配置 Base URL 时不得猜测用户的网关地址。若产品提供明确的官方服务预设，应由用户选择该预设后再生成对应地址。
5. 当前未实现的 Anthropic、OpenAI Responses、Gemini Native 等协议不得因环境变量存在或枚举值存在而被当作可用协议。
6. 正式 Provider Runtime 只通过 `ProviderProfile`、`CredentialBackend`、`ProviderCredentials`、`ProviderAdapter` 和 `ModelClient` 组成的路径工作；不得同时保留“Settings 直连 SDK”作为第二条隐式回退路径。
7. 内置文件后端的 Profile/凭据事务边界与外部 CredentialBackend 的崩溃恢复限制，分别遵循本文件第 12.15、12.16 节；不得把异常回滚描述为跨资源崩溃级原子事务。


## 6. 实施切片与验收

### PRD-02.1：统一接口定义

先完成现有代码兼容性审查和接口契约设计，再进入实现。必须说明临时 `config.py`、当前 Profile/ModelMeta、CredentialBackend、ConfigRepository 与目标接口的映射及迁移边界。PRD-02.1 只落地内部契约、运行时凭据模型、默认模型校验和默认 OpenAI Chat 归一化；不含 HTTP Client、Registry、Factory、模型目录或未实现协议 Adapter。

### PRD-02.2：Protocol Adapter Registry

交付：按 `ProviderProtocol` 协议标识注册、查询 Adapter，定义重复注册策略、未知协议处理、并发读取和注册生命周期。Provider Profile 与 Gateway Profile 是路由目标配置，不应作为协议 Adapter 的重复注册项。

注册模型与生命周期：

- Registry 在应用/Provider Runtime 初始化阶段由已知 Adapter 集合构建；完成初始化后冻结为只读映射，不提供运行期动态注册、替换或删除入口。
- Registry 的键唯一来自 `ProviderAdapter.protocol`；调用方不得额外传入一个可能与 Adapter 自身协议不一致的键。
- 同一协议重复注册必须确定性失败，不能依赖“最后注册者覆盖”或不稳定的导入顺序；使用明确的 Provider 层异常报告冲突。
- 查找未注册协议时抛出 `UnsupportedProtocolError`，不得返回默认 Adapter、猜测兼容协议或静默降级。
- 冻结后的 Registry 只执行并发安全的只读查找；初始化阶段的可变构建状态不得泄漏给运行期调用方。
- Registry 只负责协议到 Adapter 的解析，不读取 Profile/凭据/配置文件，不访问 CredentialBackend，不创建 ModelClient，不加载厂商 SDK，不发起网络请求，也不执行路由选择。
- Provider 与 Gateway 只要使用相同外部协议，就复用同一个 Adapter 实例/实现；差异由传入的目标 Profile 与运行时凭据表达，不按厂商名或目标类型重复注册。

验收：

- Mock Adapter 可注册和检索；重复注册行为确定且有测试；未知协议返回明确异常。
- Registry 不依赖具体 Provider/Gateway 名称；同一 OpenAI-compatible Adapter 可服务不同直连/网关目标。
- 初始化完成后无法通过公开 API 修改 Registry；并发读取不会出现状态变化或竞态。
- Adapter 声明的 protocol 是唯一注册键；协议键与 Adapter 不一致的注册方式不存在。
- Registry 测试不需要真实凭据、存储、厂商 SDK 或网络服务。
- Provider 层依赖边界检查确认 Registry 只依赖领域协议枚举、Adapter 契约和 Provider 错误类型。

### PRD-02.3：PydanticAI 原生 Provider 集成与生产验收

本阶段已由 ADR-001 完成架构选型：**方案 A（PydanticAI 原生 OpenAI-compatible Model/Provider）是 Agent 唯一模型执行路径。** 不再把方案 A/B 作为未决二选一，也不并行维护两套请求、重试、流解析或错误映射系统。

已完成的验证基线：
- PydanticAI 原生 Provider Spike 覆盖普通请求、工具调用及续答、流式文本、Usage、正常终态、错误、断流、超时、取消和外部 Client 生命周期。
- Bot Profile/ConfigRepository/加密凭据集成验证 API Key 注入、轮换、撤销失败关闭和固定目标快照。
- ModelRouter/ResolvedModel/ProviderRuntime 首轮实现及共享 Client 租约、事件循环隔离测试通过 CI #468。
- AgentRuntime/AgentSession 已作为应用层唯一会话入口初步实现；CI #478 覆盖固定路由、工具调用/续答、普通/流式请求、流未结束时的关闭保护，以及取消一个流不影响兄弟会话。

当前实施范围：
- 将 AgentRuntime/AgentSession 接入正式 CLI、Worker 和服务启动入口；Agent 只接收 Bot 创建和管理的 PydanticAI Model。
- 完成持久化 Route/Gateway 目标配置与模型映射；Route 只在模型获取阶段解析一次，后续调用复用同一 ResolvedModel。
- 补齐真实业务工具、结构化输出、多轮历史持久化和生产配置端到端回归。
- 使用至少两个独立 Mock 服务端验证内置直连与外部 OpenAI-compatible Gateway。
- 验证凭据轮换/撤销、共享 Client、多 Agent 高并发、单请求取消隔离和 Runtime 关闭异常恢复。

**方案 B 自定义 Model/Adapter 桥接不属于当前实施范围。** 只有方案 A 被可重复测试证明无法满足明确且不可规避的协议/安全要求时，才允许提交新 ADR 重新评估；不得将 B 作为自动回退或并行调用链。

验收：
- Agent 应用入口只有一个 Bot 管理的 PydanticAI Model/Provider 出站路径。
- Route 只在模型获取阶段解析一次；多轮、工具续答和流式请求复用同一固定目标。
- 凭据不进入 Agent Prompt、ResolvedModel 普通字段、日志、repr、异常或测试快照。
- 至少两个独立 Mock 目标覆盖普通响应、工具调用、流式、Usage、错误、超时和取消。
- 单请求取消只影响关联请求，不自动取消无关联并发请求。
- ProviderRuntime 共享 Client 只在最后一个租约释放后关闭；活动租约存在时拒绝提前关闭。
- CLI/Worker/服务接线、真实业务工具、结构化输出、多轮持久化及高并发/关闭故障注入全部通过后，才可将 PRD-02.3-A 标记完成。

### PRD-02.4：Model Router、Provider Factory 与 ResolvedModel

已实现首轮 ModelRoute、ModelRouter、不可变 ResolvedModel、ProviderRuntime/ModelLease，以及应用层 AgentRuntime/AgentSession/BotApplication 组合入口。正式 Agent 会话通过 `AgentRuntime.open_session(route)` 创建：Router 在打开会话时解析一次，Runtime 获取模型租约，AgentSession 固定使用该模型；`run()`/`run_stream()` 不允许覆盖模型。

后续交付：
- Route 持久化、ProviderProfile/GatewayProfile 两种目标类型及目标模型映射。
- 能力与协议兼容性快照；未知能力保持 UNKNOWN。
- CLI/Worker/服务启动入口的 Runtime 装配；按事件循环创建/关闭 Runtime。
- 生产高并发、取消、关闭异常恢复和凭据脱敏专项测试。

验收：同一 AgentSession 的多轮普通调用、工具调用续答和流式请求复用同一 ResolvedModel；Profile/Gateway 配置变化只影响显式重新获取后的新会话；凭据撤销阻断旧会话后续请求；单请求取消不影响兄弟会话；活动 Session/租约存在时拒绝提前关闭共享 Client。

### PRD-02.5：模型目录与元数据规范化

建议字段：

| 字段 | 说明 |
| --- | --- |
| provider_id | Provider Profile 标识 |
| model_id | 服务端原始模型 ID |
| display_name | 展示名称，可为空 |
| context_window | 上下文长度，可为空 |
| max_output_tokens | 最大输出长度，可为空 |
| tool_use | 工具调用能力状态 |
| image_in | 图片输入能力状态 |
| reasoning | 推理能力状态 |
| reasoning_levels | 已知推理等级 |
| field_sources | 各字段的数据来源 |
| fetched_at | 获取时间 |

验收：

- 以 Provider Profile + model_id 唯一定位模型。
- 保留服务端原始模型 ID。
- 缺失字段不编造，未知能力为 UNKNOWN。
- 模型目录失败不阻断已配置模型调用。
- 保留最近一次成功目录数据，刷新失败标注陈旧状态。
- `/v1/models` 不可用时允许手动指定模型。

### PRD-02.6：能力解析与用户覆盖

来源优先级：

1. 用户手动覆盖。
2. Provider 官方元数据或明确可信的服务端能力声明。
3. 远程模型目录。
4. UNKNOWN。

验收：每个字段独立记录来源和时间；目录刷新不覆盖用户值；删除覆盖后可回退；未知值不自动提升为支持；优先级和冲突处理有自动化测试。

### PRD-02.7：额度状态适配（DeepSeek 首期）

交付：

- 按实施时可核验的 DeepSeek 官方文档与接口实现只读额度状态查询。
- 只规范化官方接口实际返回的字段；未提供的已用量、上限、利用率、重置时间或套餐信息保持空值。
- 仅由用户手动触发刷新；界面读取缓存，不执行后台定时轮询。
- 额度查询失败保留最近一次有效缓存并呈现错误/陈旧状态，不阻断模型调用。
- 对不支持额度接口的 Provider 明确返回 unsupported。

验收：

- 使用 Mock 服务覆盖成功、认证失败、限流、超时、畸形响应和字段缺失。
- 不会根据余额或其他字段推算接口未提供的数据。
- 查询失败不会清除最近一次有效缓存，也不会影响普通模型请求。
- 日志、异常和缓存不泄露 API Key 或敏感 Header。
- 不新增后台轮询、计费、成本统计或 Key 池能力。

### PRD-02.8：自动化测试、文档与最终审查

交付：Registry、Adapter、Factory、Catalog、Capability 和额度状态测试；Mock HTTP 服务；流式测试；凭据生命周期/恢复说明；CI；Provider 配置与扩展文档。

验收：

- 核心测试无需真实 API Key 或真实模型服务。
- 至少两个独立 Mock 服务端实现验证同一 OpenAI Chat 兼容客户端，覆盖不同 Base URL、Header 和行为差异。
- 覆盖认证失败、超时、连接失败、服务端错误、畸形响应和流中断。
- 所有核心测试实际运行通过，不通过跳过失败测试制造绿色结果。
- CI 成功，文档与实现一致。
- 最终审查不存在未解决的阻断级问题。

## 7. 目标目录结构（非强制迁移清单）

以下仅为目标结构示意。实施前必须审查当前源码，避免重复造轮子或不必要迁移：

```text
python/
├── src/
│   ├── providers/
│   │   ├── protocols.py
│   │   ├── registry.py
│   │   ├── factory.py
│   │   ├── errors.py
│   │   ├── adapters/
│   │   │   ├── base.py
│   │   │   └── openai_chat.py
│   │   └── catalog/
│   │       ├── base.py
│   │       ├── models.py
│   │       └── capabilities.py
└── tests/
    └── providers/
        ├── test_registry.py
        ├── test_factory.py
        ├── test_openai_chat.py
        ├── test_catalog.py
        └── test_capabilities.py
```

## 8. PRD-02 总体验收清单

- [ ] Provider、Protocol、Adapter 职责清晰。
- [ ] 内部模型接口不暴露厂商 SDK 类型。
- [x] Registry 注册、查询、重复检测和异常处理通过测试。
- [ ] OpenAI Chat 兼容 Adapter 完成普通与流式请求。
- [ ] 自定义 Base URL、Header、凭据和超时可用。
- [ ] 至少两个独立 Mock 服务端验证兼容接入。
- [ ] Factory 能根据 Profile 创建统一客户端。
- [ ] Agent 不直接管理协议和凭据。
- [ ] 模型目录规范化，允许手动模型 ID。
- [ ] 目录失败不阻断已配置模型调用。
- [ ] 能力状态、字段来源和用户覆盖正确。
- [ ] 日志、异常和序列化不会泄露凭据。
- [ ] 本地 Profile 元数据、加密凭据、请求头和远程缓存边界通过测试与专项审查。
- [ ] 凭据密钥备份、恢复、轮换、权限和丢失后的不可恢复边界有明确实现/说明与测试。
- [ ] DeepSeek 额度状态适配通过成功、失败、字段缺失和缓存保留测试。
- [ ] 核心测试无需真实 API Key。
- [ ] CI 测试与基础代码检查通过。
- [ ] 文档与实现一致。
- [ ] 最终审查无阻断级问题。

**全部满足且审查通过后，PRD-02 才能标记为正式完成。**

## 9. 明确不在 PRD-02 范围

- OpenAI Responses、Anthropic Messages、Gemini Native 的完整 Adapter。
- 自动故障转移、负载均衡、限流、熔断和 Key 池。
- 除 PRD-02.7 明确限定的只读额度状态查询外，计费、成本管理和成本看板。
- TaskPackage、人工审查、Worker、群聊、结果汇聚、桌面 UI 和远程 Worker。

## 10. 开源参考与许可证规则

每个开发切片开始前，根据实际问题调研 GitHub/Gitee 项目及官方协议文档。至少核查仓库存在性、维护状态、许可证、关键源码、测试和依赖引入成本。参考架构不等于复制代码；复制代码或引入依赖前必须重新审计许可证和义务。

### 10.1 本轮开源调研对 Provider 阶段的约束

- LiteLLM 用于研究多 Provider 参数映射、错误归一化和支持矩阵；其许可证元数据当前为 NOASSERTION，未经许可证专项核验不得复制源码或加入依赖。
- llmai（Apache-2.0）仅作为共享消息/响应契约的设计参考；先比较现有 Bot 契约，不为追求覆盖厂商数量而替换内部模型。
- MCP 官方 Python SDK 与 FastMCP 分别核对；不能混淆包名、版本线和许可证。当前 MCP 依赖升级必须先完成 API/传输/运行时兼容测试。
- Provider 首期仍只实现 OpenAI Chat Completions 兼容 Adapter；Responses、Anthropic Messages、Gemini Native 不提前标记可用。
- 详细候选、仓库状态、许可证初筛与后续 PRD-03/04 的借鉴映射见 [开源项目调研与复用决策](OPEN_SOURCE_RESEARCH.md)。

### 10.2 PRD-02 开源复用验收补充

- [ ] 明确每项复用是“概念参考”“协议依赖”还是“源码复制”，不得混为一谈。
- [ ] 新增依赖必须说明解决的问题、版本、许可证、传递依赖和安全扫描结果。
- [ ] 参考代码不得把第三方 SDK 类型泄露进 Domain 或 Agent 公共契约。
- [ ] Provider 兼容测试至少覆盖两个独立 Mock 服务端；不能以单一官方服务成功代替。
- [ ] 未经许可证核验的仓库不得复制源码或纳入运行时依赖。

## 11. 执行规则

1. `main` 是正式主线；`testing` 是长期测试专用分支。所有测试验证在 `testing` 进行，验收通过后再按明确步骤更新 `main`。
2. 不得擅自创建、删除或改名任何分支；尤其不得删除 `testing`。每次 Git 写入前合并执行自检与项目审查。
3. 不要求创建 GitHub Pull Request；PRD-00、PRD-01 等是项目阶段编号。
4. 严格按 PRD-02.1 至 PRD-02.8 的依赖顺序推进；若切片有明确依赖可拆分并行，必须记录理由和接口边界，不得跳过验收门槛。
5. 每个切片开始前审查现有源码、PRD-02 凭据接口和相关开源实现。
6. 每个切片先定义目标、影响面、测试和验收标准，再修改代码。
7. 未实际运行的测试不得标记通过。
8. 不把本地凭据实验性代码视为已验收，也不将 PRD-02 计划整理视为 PRD-02 实现完成。

## 12. Provider 接入层兼容性、安全与可靠性补充

本节补充 PRD-02 的跨服务兼容性与网络边界要求。它不扩大首期协议范围：PRD-02.3 仍只正式实现 OpenAI Chat Completions 兼容协议。

### 12.1 公共接口稳定性与版本策略

- 内部契约不暴露 httpx、OpenAI SDK 或其他厂商 SDK 的请求/响应对象。
- Profile、ModelRequest、ModelResponse、StreamEvent、ModelMetadata 和错误码均应有明确字段语义与默认值。
- 新增非必填字段优先保持向后兼容；字段重命名、删除或语义变化必须提供迁移说明和兼容测试。
- 外部协议版本、内部契约版本和 SDK 版本分别记录，不得混为一个版本号。
- Adapter 必须明确声明支持的协议子集、可选能力和不支持的参数。
- 未知服务端响应字段可忽略，但必需字段缺失、类型错误或语义冲突必须返回稳定错误。
- 对服务端新增的错误码，应保留可诊断的安全摘要并映射到稳定内部错误类别，不将原始敏感响应直接写入日志。

### 12.2 HTTP 请求与网络安全

**实现状态记录（2026-12-10，CI Run #543）：**

- 已在 ProviderProfile 增加默认关闭的 `allow_private_network` 策略字段，并将其快照到 ResolvedModel。未显式启用时，loopback、RFC1918、IPv6 ULA、link-local、保留地址及其他非公网目标均在连接层拒绝；云元数据/link-local 目标即使开启私网授权仍拒绝。
- 已在实际 Provider TCP 连接层执行 DNS 解析和逐条地址校验；同一 DNS 响应中混入被禁止地址时整体失败。通过已验证的 IP 字面量建立 TCP 连接，保留原始域名用于 HTTP Host/TLS SNI，并在每次新建连接时重新解析，避免仅在配置保存阶段检查造成 DNS rebinding 绕过。
- 已禁用 Provider HTTPX2 Client/Transport 的环境代理继承（`trust_env=False`），并保持自动重定向关闭（`follow_redirects=False`）。TLS 证书验证未关闭。
- 明文 HTTP 只有在 `allow_private_network=True` 时才允许，且只允许已明确授权的本机/可信私网地址；明文 HTTP 访问公网地址仍然拒绝。scheme 判断统一使用 URL parser 的规范化结果，避免 `HTTP://` 等大小写形式绕过明文策略。
- IP 分类采用“global 且非 reserved”才允许公网目标；额外拒绝 IPv4-mapped 未授权地址、NAT64 well-known 前缀、6to4、Teredo、IPv4/IPv6 link-local、multicast、unspecified、CGNAT 和文档/基准测试等特殊用途网段。私网授权只覆盖明确列出的 loopback、RFC1918 与 IPv6 ULA，不扩大到所有非公网地址。
- CI #566 验证 scheme 大小写策略；CI #569 的 135 项测试覆盖 IPv4-mapped、IPv6 ULA、NAT64/6to4/Teredo 和其他特殊地址拒绝，并通过边界检查、MCP 自检、依赖漏洞审计及许可证清单生成/上传。HTTPX2/HTTPCore2 传输集成当前精确锁定为 2.18.1；升级时必须重新验证自定义 NetworkBackend 注入点。

**仍未完成的边界：** `allow_private_network` 目前是 Profile 数据字段，尚未接入桌面/设置 UI 的显式风险提示与用户确认流程；模型目录、额度查询或后续新增的其他 HTTP 出站模块必须共用同等网络策略，不能因 Provider Runtime 已加固就默认视为整个应用所有出站请求均安全；响应体大小、流事件大小/数量和总请求资源预算仍需专项实现与测试。PRD-02 总体验收仍未完成。

- Base URL 必须解析并校验 scheme、host、port 和路径；默认只允许 HTTPS。允许 HTTP 时仅限用户明确配置的本机/可信局域网场景，并给出明示风险。
- 禁止 URL 中嵌入用户名、密码或 API Key；凭据只能通过受控 Header 注入。
- 自定义 Header 必须校验名称和值，拒绝换行符及可能造成 Header 注入的控制字符；敏感 Header 在展示、日志和异常中脱敏。
- 禁止默认跟随跨主机重定向携带 Authorization；重定向策略必须可测试且安全失败。
- 对用户自定义 Base URL 防范 SSRF：拒绝非预期的 loopback、link-local、私有网段、云元数据地址和危险协议；对明确允许的本地服务提供受控例外。域名解析与重定向后目标也必须重新校验，避免 DNS rebinding 绕过。
- 设置连接、读取和整体请求超时；限制响应体、流事件大小和解析资源，避免无限等待或内存耗尽。
- TLS 证书验证默认开启，不提供静默关闭校验的路径。
- 错误信息不得回显完整请求 Header、凭据、完整敏感 URL 或未经筛选的服务端响应正文。

### 12.3 SSE 流式处理契约

- 按 SSE 事件边界解析，不假设一次网络读取对应一个完整事件。
- 正确处理分片、换行、注释行、空行、UTF-8 多字节字符和末尾未完整事件。
- 识别正常结束标记、服务端错误、连接中断和读取超时；不把流中断伪装成成功结束。
- 对重复终态、终态后数据、畸形 JSON 和超大事件执行确定的错误策略。
- 消费者取消时必须关闭响应流并释放连接；取消语义继续传播为 asyncio.CancelledError。
- 若服务端返回 usage，按契约发出 usage 事件；缺失用量不得推算。
- 流事件必须遵守 5.1 的唯一 start、唯一 terminal 和终态后禁止继续发事件规则。

### 12.4 重试与幂等边界

- PRD-02 首期不自动重试模型生成请求，避免重复计费、重复生成或重复副作用。
- 连接建立前失败与请求已发送后的超时必须区分；后者不能推断服务端没有执行。
- 若未来增加重试，必须由独立需求批准，并明确可重试错误、最大次数、退避、抖动、Retry-After、幂等键和用户可见状态。
- 模型目录 GET 请求可采用有限重试，但必须有总耗时上限；额度查询仍由用户手动触发，重试策略不得形成后台轮询。
- 任何重试都不得重放不安全的自定义操作或未经确认的请求体。

### 12.5 凭据存储专项验收

本地 Profile/凭据存储与 HTTP Adapter 分开测试，并在 Factory 集成时验证端到端秘密生命周期：
- 密钥文件创建采用安全权限；已有文件权限异常时明确报错或提示修复，不静默继续。
- 原子写入、并发写入、进程中断、磁盘空间不足和损坏文件均有确定行为。
- 加密数据、密钥文件和 Profile 元数据分离；普通导出、repr、日志和异常不泄露明文。
- 密钥丢失、备份恢复、密钥轮换和旧数据迁移有明确流程；无法恢复时必须明确告知，不得承诺找回。
- CredentialBackend 操作失败时不得留下“Profile 已保存但凭据引用失效”的静默不一致；需要定义补偿或恢复步骤。
- 测试使用临时目录和测试密钥，不读取用户真实凭据。

### 12.6 模型目录与缓存一致性

- 模型目录刷新应设置超时、响应大小限制和数据校验。
- 目录刷新失败时保留最后一次有效快照，并记录更新时间、陈旧状态和错误类别。
- 目录响应不可信；不得执行响应内容、导入响应指定的代码或将其直接作为能力授权。
- 用户手动模型 ID 与远程目录条目并存；目录缺失不能删除用户手动配置。
- 缓存格式需版本化；升级失败时保留旧缓存或隔离损坏文件。
- 能力覆盖按字段独立保存，刷新目录不得覆盖用户覆盖值。

### 12.7 Provider 专项测试矩阵

| 类别 | 必测场景 | 预期结果 |
| --- | --- | --- |
| 配置 | 空模型 ID、非法 URL、错误 Header、缺失凭据 | 构造阶段拒绝并返回稳定错误 |
| HTTP | 连接失败、TLS 失败、401/403、429、5xx、畸形 JSON | 分类明确，不泄露秘密 |
| 超时 | 连接超时、读取超时、总超时 | 有界退出，状态明确 |
| SSE | 分片、跨包事件、UTF-8 分片、结束标记、错误事件、断流 | 事件顺序正确，不伪造成功 |
| 取消 | 消费者取消、请求取消、流读取期间取消 | 传播取消并释放连接 |
| 安全 | 重定向、跨主机、私网/元数据地址、DNS 变化、超大响应 | 按策略阻止或受控允许 |
| 兼容 | 两个独立 Mock 服务端、不同 Base URL/Header/错误行为 | 同一内部契约表现一致 |
| 凭据 | 日志、repr、异常、导出、损坏、权限、轮换 | 无明文泄漏，失败可诊断 |
| 目录 | 缺失端点、字段缺失、未知字段、刷新失败、缓存损坏 | 手动模型仍可用，旧缓存按规则保留 |
| 额度 | 成功、未授权、限流、超时、字段缺失 | 仅呈现官方实际提供字段，失败保留缓存 |

### 12.8 PRD-02 切片完成定义补充

每个 02.x 切片除原验收标准外，还必须提交：
- 变更文件清单和公共接口差异。
- 对应测试命令及真实运行结果。
- 兼容性说明（新增、变更、弃用和不支持行为）。
- 安全影响和秘密数据流说明。
- 开源依赖/代码复用决策（没有新增时明确写“无”）。
- 未解决问题及是否阻断下一切片的结论。

02.1 必须先审查现有契约，再确认稳定性等级；不得为了提前满足后续需求一次性加入未验证的工具调用、多模态或其他协议专有字段。

### 12.9 PydanticAI 集成与 Provider 执行路径决策门

当前 Bot 已定义 ModelClient、ProviderAdapter 和统一请求/响应/流事件契约；Agent 编排框架选择 PydanticAI，但 PydanticAI 的模型执行接入方式仍未决。为避免同时维护两套完整模型抽象，PRD-02.3 实现真实 HTTP Adapter 前必须完成一次最小集成 Spike。

对照方案：
1. **PydanticAI 原生 OpenAI 兼容路径：** 由 Bot Profile/Factory 提供 Base URL、模型 ID、凭据和请求配置，构造 OpenAICompatibleProvider 与 OpenAIChatModel。Bot 仍负责 Profile、凭据、模型目录、能力和安全校验；PydanticAI 负责模型执行适配。
2. **Bot 自有契约桥接路径：** 将 ModelClient 包装为 PydanticAI 自定义 Model，由 Bot Adapter 负责外部协议请求与归一化。该路径必须补齐 Agent 实际需要的工具调用、多内容部件、usage、流式事件和终态映射，不能仅以纯文本 chat 测试通过作为完成依据。

Spike 必须覆盖：
- 至少两个独立 OpenAI-compatible Mock 服务端，以及不同 Base URL、认证 Header 和可选参数行为。
- 普通响应、工具调用请求/响应、流式文本、流式工具调用、usage、正常结束、服务端错误、连接中断、超时和调用方取消。
- 自定义 Header 的校验与脱敏；不得在日志、异常和快照中泄露凭据。
- PydanticAI 与当前锁定依赖版本的 API 兼容性和升级成本。
- 方案的依赖数量、维护成本、可测试性、协议扩展方式和未来自定义 Provider 成本。

决策规则：
- 优先选择能够复用 PydanticAI 已有兼容模型、同时满足 Bot Profile/凭据/安全边界的最小方案。
- 只有原生兼容路径无法满足明确的协议或安全需求时，才采用自有自定义 Model/Adapter。
- 最终只保留一个 Agent 模型调用主路径；不得在 Agent 内部同时维护两套独立请求重试、流解析和错误归一化逻辑。
- 现有 PRD-02.1 契约在 Spike 前保持不变；若决定调整，必须先记录 ADR、兼容性影响和迁移测试，不得直接删除已落地契约。
- PydanticAI 的 Deferred Tools/ApprovalRequired 可用于工具级暂停，但 TaskPackage 级审批、审批持久化、授权校验和审计仍由 Bot 控制。
#### 12.9.1 两种方案的真实含义与当前代码状态（审查修正，2026-12-08）

**最终选型已确定：方案 A 是 Agent 唯一模型执行路径；方案 B 不实施，也不作为隐式回退。** A 与 B 是 Agent 模型执行架构候选，不是两次模型调用，也不是并行运行的双路由。内置 Provider Route 与外部 Gateway Route 则是模型目标来源，两者属于不同维度。

| 代码/方案 | 当前事实 | 当前状态 |
| --- | --- | --- |
| Bot ModelClient / ProviderAdapter / AdapterRegistry | 保留厂商中立内部契约与不可变 Registry；不承载 PydanticAI Agent 的必经调用链 | 独立内部扩展点，不是 Agent 出站路径 |
| PydanticAI 原生 Provider | 普通请求、工具调用/续答、流式文本、Usage、超时、错误、断流、取消及 Client 生命周期已有 Spike 覆盖 | 方案 A 的协议执行基础 |
| ModelRoute / ModelRouter / ResolvedModel | 已实现；解析时读取 Profile 一次，生成不含秘密的不可变目标快照 | 核心路由已实现 |
| ProviderRuntime / ModelLease | 已实现；共享 AsyncOpenAI Client、租约释放、事件循环隔离已有测试 | Runtime 核心已实现 |
| AgentRuntime / AgentSession | 已实现应用层会话入口；固定 Route、工具续答、普通/流式请求、取消兄弟会话隔离通过 CI #478 | 应用层初版已实现；CLI/Worker/服务接线待完成 |
| 方案 A | Bot 校验 Profile/Route、固定目标并管理凭据与 Runtime；PydanticAI 原生 Model/Provider 负责 Agent 模型执行 | 唯一选定路径 |
| 方案 B | PydanticAI 自定义 Model → Bot ModelClient → Bot Adapter | 未实施；仅在 A 被明确证据证明无法满足不可规避要求时，通过新 ADR 重新评估 |

因此，当前不存在两套并行 Agent 模型调用链。方案 A 的路由、Runtime 和应用层会话入口已有首轮实现；但 CLI/Worker/服务启动接线、持久化 Route/Gateway、结构化输出和生产生命周期压力验收尚未完成，PRD-02 整体仍未验收。

#### 12.9.2 必须消除的接口职责冲突

当前 PRD 同时出现两种表述：一处把 ModelClient 定义为 Agent 内核直接依赖的统一模型接口；另一处又要求优先采用 PydanticAI 原生兼容模型。若不先作架构决策，后续可能出现 Agent 直接调用 PydanticAI Provider、另一部分代码调用 Bot ModelClient 的双入口风险。

- 若选方案 A：PydanticAI Model/Provider 是 Agent 唯一执行入口；Bot Router/Factory/ResolvedModel 负责固定目标、凭据引用和生命周期。必须明确 ModelClient 是被重新定位为其他内部消费者的可选端口，还是不再作为 Agent Runtime 的必经层；不得再为 Agent 保留第二个直连 SDK 入口。
- 若选方案 B：PydanticAI Agent 只调用自定义 Model；自定义 Model 只调用 Bot ModelClient；ModelClient 只调用已解析 Adapter。Bot ModelClient 成为唯一模型出站端口。必须先扩展当前纯文本契约，支持工具调用、工具结果、结构化输出、流式工具增量和终态映射；不能丢弃 PydanticAI 消息部件。
- **当前契约的实际阻断点：** ChatMessage.content 目前只有字符串；ModelRequest 只有 model_id/messages/temperature/max_tokens；ModelResponse 只有字符串 content 与 finish_reason/usage；ModelStreamEvent 只有 start/text_delta/usage/end/error。当前契约没有工具定义、工具调用 ID/参数、工具结果关联、结构化输出 Schema、多模态 content parts 或流式工具调用增量。故方案 B 现在无法无损承载 PydanticAI Agent 的完整工具调用与续答；这不是方案 A 的阻断项，也不能通过把 JSON 塞进 content 文本来绕过。
- 若未来选择方案 B，必须先定义向后兼容的契约扩展：保留现有纯文本构造方式；增加有版本边界的内容部件、工具定义/选择、assistant tool calls、tool result、结构化输出约束、流式工具增量与终态；为未知部件定义拒绝/降级策略；为每项新增字段提供序列化兼容测试。只有扩展完成后才实现 PydanticAI 自定义 Model 桥接。
- 两种方案都必须由 Bot 在模型获取阶段解析一次 Route，并固定 ResolvedModel；不能在每次 Agent 请求中重新选择 Route。
- 两种方案都必须保证凭据不进入 Agent Prompt、普通序列化、日志或异常；Agent 不能直接读取 CredentialBackend。
- 两种方案都必须保证共享 HTTP Client 的所有权唯一，Agent/Model 退出不能关闭其他 Agent 仍在使用的共享资源。

#### 12.9.3 Spike 的补充验收矩阵

| 验证项 | 方案 A 必须证明 | 方案 B 必须证明 |
| --- | --- | --- |
| 路由固定 | PydanticAI Model/Provider 持有已解析目标；多轮/工具续答不重新路由 | 自定义 Model 持有同一 ResolvedModel/ModelClient；续答不重新路由 |
| 凭据边界 | Bot 安全地向 Provider 注入凭据；Agent 无法读取秘密 | 凭据只在 Bot Adapter/Client 边界使用 |
| 唯一出站入口 | Agent 只有一个 Bot 创建和管理的 PydanticAI Model/Provider | Agent 只有一个自定义 Model，且其唯一依赖是 Bot ModelClient |
| 工具调用 | PydanticAI 原生 OpenAI 模型正确执行工具调用和续答 | 工具定义、调用、结果和续答可无损穿过 Bot 契约 |
| 流式/取消 | 流事件、Usage、错误和取消正确；取消只影响关联请求 | Bot StreamEvent 与 PydanticAI 流事件映射正确；取消只影响关联请求 |
| 资源所有权 | Provider Runtime 持有共享 Client，Agent 不能提前关闭 | Bot Runtime 持有共享 Client，Model/Agent 不能提前关闭 |
| 扩展成本 | 新增 OpenAI-compatible 目标复用 Provider，非兼容协议有清晰扩展方式 | 新协议只扩展 Bot Adapter，不污染 Agent 核心契约 |

当前原生 Spike 仅覆盖方案 A 的基础对照行为（独立目标、工具调用、文本流、Usage、超时、错误、取消和 SDK Client 生命周期），并不覆盖 Bot 的 Router、ResolvedModel、CredentialBackend、Provider Runtime 和配置变更固定绑定，因此不能据此判定方案 A 已通过，也不能判定方案 B 已失败。


#### 12.9.5 当前验证进展（2026-12-08）

方案 A 的 Bot 边界集成已取得第一批自动化证据，但尚未达到 02.3-A 完整验收：

- CI #437：原生 Provider 对照基线通过。
- CI #440：HTTPX2/HTTPCore2 2.18.1 锁文件更新、依赖安装、单元测试、边界检查、MCP 自检、漏洞审计和许可证清单全部通过。
- CI #441：新增 Bot Profile/ConfigRepository 集成测试全部通过；该测试使用真实本地加密凭据仓库，而非测试中硬编码 Profile/Key。
- CI #468：首轮 ModelRouter/ResolvedModel/ProviderRuntime 集成实现通过全部 CI；依赖锁定、96 项单元测试、Provider 边界自检、MCP 自检、漏洞审计和许可证清单全部通过。
- 新增 `providers/routing.py`：`ModelRouter.resolve()` 对每次解析只读取一次 Profile，生成不含秘密的不可变 `ResolvedModel`；Profile 更新只影响下一次显式解析。
- 新增 `bot/integrations/pydantic_ai_runtime.py`：Runtime 根据 ResolvedModel 创建 PydanticAI Model；同一目标快照共享 AsyncOpenAI Client，按租约计数在最后一个租约释放后关闭；单个 Runtime 固定绑定一个事件循环，跨循环使用明确拒绝。
- API Key 每次请求经异步凭据回调读取；自定义 Header 在 Client 创建时快照，更新 Header 需显式重新解析并创建新租约。自定义 Header 不允许覆盖内置认证头，以免绕过 API Key 轮换/撤销。
- CI #478：应用层 `bot.application.agent_runtime.AgentRuntime` 与 `AgentSession` 通过端到端测试。会话只解析一次 Route；工具调用/续答、普通请求和流式请求复用同一固定模型；Profile 更新只影响新会话；流未结束时禁止释放 Session；取消一个流不会取消共享 Client 上的兄弟会话；活动 Session 阻止 Runtime 提前关闭。
- CI #517：新增 `BotApplication` 组合入口，验证持久化 Route 到 AgentSession 的完整装配；关闭请求会阻止新会话，但不会取消已有会话；已有会话释放租约后可完成最终关闭。110 项测试、Provider 边界检查、MCP 自检、漏洞审计和许可证清单全部通过。
- CI #509：修复共享 Client 关闭失败后的资源追踪；关闭失败时保留资源记录、阻止新租约，并允许 Runtime 重试清理。新增失败两次、第三次关闭成功的故障注入测试；109 项单元测试、Provider 边界检查、MCP 自检、漏洞审计和许可证清单全部通过。
- AgentSession 不允许在单次 `run()`/`run_stream()` 或 `agent_options` 中覆盖 model；应用层只通过 `AgentRuntime.open_session(route)` 获取会话，避免重新引入第二个模型选择入口。
- 同一 PydanticAI Model 在 API Key 轮换后，通过 OpenAI SDK 3.65.0 的异步 API-key provider 按请求读取新 Key；凭据撤销时在发出 HTTP 请求前失败关闭。
- Profile 的 Base URL 更新不改变已创建 Model 的目标；只有显式重新读取 Profile 并创建新 Model 后才访问新目标。该测试验证固定目标快照行为，但不等同于生产 ModelRouter 已实现或证明 Router 只解析一次。
- `ProviderCredentials` 的 repr 与普通序列化输出不包含测试密钥；Agent context 退出后外部创建的 SDK Client 仍由 Bot/测试所有者负责关闭。

**仍未通过/尚未实现的验收项：**

1. ModelRouter/ResolvedModel/ProviderRuntime 与应用层 AgentRuntime/AgentSession 已有首轮实现；仍需接入正式 CLI/Worker/服务启动入口，并补齐持久化 Route、Gateway 目标类型与完整应用装配。
2. AgentRuntime 已有同一会话的工具调用/续答、普通请求和流式固定目标测试；仍需补齐真实业务工具集、结构化输出、多轮历史持久化和生产配置下的端到端回归。
3. 基础共享 Client 租约、最后租约关闭、活动租约保护、取消一个流不影响兄弟会话已有测试；CI #509 已验证单个 Client 关闭连续失败后保留资源并由 Runtime 重试清理；多 Client 并行关闭、高并发压力和取消期间清理故障注入仍需专项验证。
4. 单个 Runtime 绑定事件循环并拒绝跨循环使用已有测试；生产应用按事件循环创建/关闭 Runtime 的装配仍需验证。
5. API Key 轮换/撤销已有测试；自定义 Header 采用目标快照，更新后需显式重新解析；日志、异常和运行时诊断的端到端脱敏仍需补充。
6. `hello_agent.py` 已移除裸 SDK Client 创建；当前只读取旧 Settings 并输出配置状态，不属于正式 Agent Runtime，也不构成第二个客户端入口。生产入口稳定后可删除该旧配置自检脚本。

因此，CI #478 证明方案 A 的应用层 AgentRuntime 已覆盖固定路由、工具、流式与并发取消的首轮端到端路径，但 CLI/Worker 接线、持久化 Route/Gateway 和生产生命周期压力验收仍未完成；PRD-02.3-A 保持未完成，PRD-02.3-B 不启动，main 不更新。
#### 12.9.6 决策后的实施顺序

1. 方案 A 已由 ADR-001 正式选定；不得再把 A/B 描述为尚待二选一，也不得并行接入 B。
2. 完成 CLI、Worker 和服务启动入口的 AgentRuntime 装配；所有 Agent 会话通过 `AgentRuntime.open_session(route)` 创建。
3. 完成 Route 持久化、GatewayProfile/目标类型、模型映射和能力快照。
4. 补齐真实业务工具、结构化输出、多轮历史持久化，以及至少两个独立 Mock 目标的端到端回归。
5. 验证多 Agent 高并发、单请求取消不影响无关联并发会话、租约释放和 Runtime 关闭异常恢复。
6. 只有方案 A 被可重复测试证明无法满足明确且不可规避的协议/安全要求时，才允许提交新 ADR 重新评估方案 B；不得把 B 作为自动回退链。
7. PRD-02.3-A 生产验收全部通过前，不将未验收内容同步到 `main`。

### 12.10 混合模型转接路由实施与验收

#### 目标架构

混合路由描述的是**模型目标来源**，不是两套 Agent 模型执行框架。Agent 模型执行统一采用 ADR-001 选定的方案 A：PydanticAI 原生 OpenAI-compatible Model/Provider。Bot 在模型获取阶段解析并固定目标，ProviderRuntime 按 ResolvedModel 创建并管理运行时资源。

V1 支持两类显式目标：

- **Built-in Provider Route（默认）：** Bot 直接连接用户配置的模型服务。
- **External Gateway Route（可选）：** Bot 连接用户明确配置的外部模型网关公开 API。若网关提供 OpenAI Chat-compatible API，则复用同一 PydanticAI 原生 Provider，仅目标 Base URL、凭据引用和模型映射不同；不因目标是 Gateway 就复制一套模型请求/流解析实现。

逻辑调用链：

```text
模型获取/解析阶段（只执行一次）
        ↓
Bot ModelRouter：校验 Route/Profile/模型映射
        ↓
ResolvedModel：不可变目标快照（不含秘密）
        ↓
Bot ProviderRuntime：创建/复用 PydanticAI Model/Provider 与共享 Client
        ↓
AgentRuntime.open_session(route)：创建固定目标 AgentSession
        ↓
AgentSession.run / run_stream：复用同一 Model/Provider
```

固定的是路由目标和解析配置，不是只建立一次网络连接。每次模型生成仍会向已固定的目标发起网络请求。

#### 职责与配置边界

| 概念 | 职责 | 不负责 |
| --- | --- | --- |
| ProviderProfile | 描述直连模型服务的协议、Base URL、模型、Header 与凭据引用 | 不保存凭据明文；不负责 Agent 编排 |
| GatewayProfile（待实现） | 描述外部网关地址、公开 API 协议、认证引用和网关侧模型映射 | 不保存凭据明文；不等同于具体模型 Provider |
| Route | 将 Agent/模型选择绑定到一个明确目标与模型标识 | V1 不隐式多目标切换 |
| ModelRouter | 验证并解析 Route，产生可审计的 ResolvedModel | 不代理每次生成请求，不做自动故障转移 |
| ProviderRuntime | 根据 ResolvedModel 创建/复用 PydanticAI Model/Provider 和 HTTP Client，管理租约及资源关闭 | 不做每轮重新路由；不把 SDK 类型泄漏到通用 providers 契约层 |
| PydanticAI 原生 Provider | 执行 OpenAI-compatible 模型请求、工具调用续答和流式响应 | 不管理 Bot Profile、凭据存储或路由策略 |
| AgentRuntime / AgentSession | 应用层唯一会话入口；固定 ModelLease，管理 run/stream 活动操作和会话关闭 | 不重新路由、不允许单次调用覆盖模型、不管理 Provider 凭据 |
| Bot ModelClient / AdapterRegistry | 保留厂商中立内部契约及独立消费者扩展点 | 不作为方案 A 下 Agent 的第二条模型出站路径 |

#### V1 最小范围

1. Agent 只持有由 Bot 创建和管理的 PydanticAI Model，不直接创建 SDK Client、不读取凭据、不判断 Provider/Gateway 类型。
2. Route 显式绑定到一个 ProviderProfile 或 GatewayProfile，并明确 model_id；目标类型决定固定上游地址和凭据引用。
3. 内置 Provider Route 可独立运行，不要求外部 Gateway。
4. External Gateway Route 首期仅承诺经过测试的 OpenAI-compatible API；不宣称支持所有网关私有功能。
5. 两类目标复用同一 PydanticAI 原生 Provider 执行路径；协议不兼容时必须先定义独立能力和 ADR，不得偷偷切换到方案 B。
6. 两类目标都必须遵循同一套 URL/SSRF、TLS、超时、Header 注入、凭据脱敏和响应安全规则；网络例外必须显式、受控并有测试。
7. 路由决策和调用记录使用稳定关联 ID；日志只记录脱敏后的 Profile/Route ID、协议、模型、耗时、Usage（若可用）和错误类别，不记录 Key、Authorization 或敏感 Header。
8. Route/Profile/Gateway 配置变更不改变既有 ResolvedModel；只有显式重新获取模型才应用新配置。

#### 暂不纳入 V1

- 自动故障切换或自动选择备用模型。
- 多上游负载均衡、权重路由、动态路由和模型自动降级。
- 熔断、全局限流、Key 池、虚拟 Key、租户级配额。
- 将 Bot 路由独立部署为面向其他项目的公共 API 服务。
- 对外部网关私有 API、私有数据库或管理面板的深度集成。
- 为 Agent 并行维护 PydanticAI 原生路径与 Bot 自定义 Model/ModelClient 路径。

#### 当前实现与剩余工作

- 已实现：ModelRoute、ModelRouter、不可变 ResolvedModel、ProviderRuntime、ModelLease、AgentRuntime 和 AgentSession；CI #468/#478 已通过首轮自动化检查。
- 尚待实现/验收：CLI/Worker/服务启动入口装配、持久化 Route、GatewayProfile/目标类型、网关模型映射、能力快照、真实业务工具、结构化输出、多轮历史持久化、多 Agent 并发压力和关闭异常恢复，以及两个独立 Mock 目标的完整端到端回归。
- 在上述工作完成前，不得把外部 Gateway 目标标记为已交付，也不得把 PRD-02 整体标记为完成。

#### 验收标准

- [ ] Bot 不配置外部网关时，内置 Provider Route 可独立完成模型调用。
- [ ] 用户可显式配置外部 Gateway Route，并通过经测试的 OpenAI-compatible API 完成模型调用。
- [ ] Route 到 Provider/Gateway 与模型的解析确定、可测试、可审计。
- [ ] 两类目标使用同一 PydanticAI 原生模型执行路径；不产生第二套 Agent 出站调用链。
- [ ] 普通响应、工具调用续答、流式、Usage、错误、超时和取消均有真实 Mock 回归。
- [ ] 至少两个独立 Mock 服务端分别验证内置直连与外部网关；测试不能用同一个 Mock 实例伪装两类目标。
- [ ] 凭据仅由 Bot 凭据边界注入；Agent 不读取 Key；日志、异常和快照无秘密泄漏。
- [ ] 未知路由、能力不支持、配置错误和目标不可达均返回稳定错误，不发生静默模型切换。
- [ ] 单请求取消不影响无关联并发请求；共享 Client 只在最后租约释放后关闭。
- [ ] V1 不实现自动故障切换、负载均衡、熔断、自动模型降级或公共网关部署。

### 12.11 模型获取时解析与固定路由复用（确认决策，2026-12-08）

本节进一步明确 12.10 的路由执行时机：**路由只在获取/解析模型时执行一次；模型获取成功后，后续调用复用该次解析结果。** Model Router 不是每次生成请求都重新运行的动态路由器。

#### 生命周期

```text
用户/Agent 请求获取模型
        ↓
Model Router：验证 Route、目标 Profile、模型映射和安全策略
        ↓
ResolvedModel：固定的目标绑定与模型执行句柄/工厂结果
        ↓
PydanticAI Agent Runtime
        ↓
后续普通调用、连续对话、工具调用后续答、流式调用
        （复用同一个 ResolvedModel，不重新选择 Route）
```

#### ResolvedModel 的语义

- 表示一次成功模型解析所确定的目标：Route ID、目标类型（Built-in Provider / External Gateway）、目标 Profile ID、外部模型 ID/网关映射、协议与能力快照版本，以及必要的安全配置引用。
- 可以持有已构造的 PydanticAI Model/Provider 执行对象，或持有等价的不可变执行句柄；具体实现由 Spike 决定。
- 不得包含 API Key、Authorization 或自定义敏感 Header 明文；凭据必须由 Bot CredentialBackend/安全注入边界按引用提供。
- 解析结果对 Agent 调用期间保持固定。不能因为某次请求失败、模型目录刷新或其他 Route 配置变化而隐式改绑目标。
- 凭据轮换、Profile 修改、Route 修改或模型映射变化不自动修改现有 ResolvedModel；通过显式重新获取模型/重建 Agent 生效。凭据引用对应的秘密可按安全策略在实际请求时读取最新值，但不得因此改变目标身份。
- 目标不可达、认证失败或能力不支持时，按原目标返回稳定错误；V1 不自动选择备用目标。
- ResolvedModel 的生命周期应有明确所有者和释放/关闭机制；若底层持有 HTTP Client 或连接池，应在 Agent/会话结束或句柄销毁时正确释放。

#### Spike 必须验证

1. 分别通过两个独立 Mock 服务端完成模型获取，解析结果分别固定到内置 Provider 与外部 Gateway。
2. 同一个 ResolvedModel 连续执行多轮普通请求、工具调用后的续答和流式请求；确认每次都访问同一目标，且不会再次调用 Router 选择逻辑。
3. 修改默认 Route、Provider/Gateway Profile 或模型目录后，既有 ResolvedModel 仍保持原绑定；显式重新获取后才采用新配置。
4. 目标服务不可用时返回该目标的错误，不会自动访问另一个 Mock 服务端。
5. 凭据轮换/更新不得改变目标绑定；日志、repr、序列化和异常不得暴露秘密。
6. 验证 PydanticAI Model/Provider 与 HTTP Client 的生命周期、并发安全和关闭行为。

#### 验收标准

- [ ] 路由选择只发生在模型获取/解析阶段；执行阶段不重新选择 Route。
- [ ] ResolvedModel 的目标身份和模型映射在其生命周期内固定。
- [ ] 多轮对话、工具调用续答、普通和流式请求复用同一解析结果。
- [ ] Route/Profile 配置变化只影响显式重新获取后的新 ResolvedModel。
- [ ] 目标失败时明确报错，不静默切换目标。
- [ ] 凭据明文不进入 ResolvedModel 的普通字段、序列化或日志。
- [ ] 资源生命周期、关闭和并发使用行为有测试。

此决策不要求 Router 自己代理每一次模型 HTTP 请求。若 Spike 证明 PydanticAI 原生模型可以安全持有已解析的目标和凭据注入边界，则优先采用该方式；Bot 仍拥有模型解析、配置、安全和生命周期控制权。


#### 12.11.1 固定快照与配置更新规则

- ResolvedModel 至少固定 Route ID、目标类型、目标 Profile ID、协议、上游 model_id、模型别名映射、配置版本/快照标识和能力快照。可以采用不可变 DTO 加非序列化运行时句柄。
- 默认 Route、Profile 地址/Header/协议、模型映射或目录刷新发生普通变更时，不得后台重解析或改变既有 ResolvedModel；只有显式切换模型、刷新绑定或重建 Agent 才创建新结果。
- 模型目录刷新只更新目录缓存，不改变既有绑定；服务端删除旧模型时，旧绑定应返回明确 ModelNotFound/稳定错误。
- 配置快照可用于审计，但运行时 Model、HTTP Client、秘密和可复用认证 Header 不得序列化进普通配置或 SQLite。

#### 12.11.2 凭据轮换与撤销

- ResolvedModel 只持有 CredentialRef 或受控句柄，不持有 API Key、Authorization 或敏感 Header 明文。
- 同一 CredentialRef 的秘密轮换可以在实际请求时读取新值，但不能改变目标 Profile、协议或 model_id。
- 凭据撤销、禁用、丢失或权限失效必须阻断旧 ResolvedModel 的后续请求；不得回退到其他凭据或 Route。
- 凭据获取、刷新和异常路径不得将秘密写入日志、repr、异常、快照或测试报告。

#### 12.11.3 生命周期与并发

- Agent/会话容器持有 ResolvedModel；若底层 HTTP Client 由多个 Agent 共享，则由应用级 Provider Runtime/Client Pool 持有并管理，ResolvedModel 只引用受控句柄。
- 资源所有权必须唯一：PydanticAI Agent/Model/Provider 只负责进入和退出其自身生命周期；由 Bot 注入 Provider 的外部 HTTP Client 不转移所有权，仍由创建它的 Provider Runtime 关闭。不得让任一 Agent 单独关闭仍被其他 Agent 使用的共享 Client。
- Provider Runtime/Client Pool 必须明确事件循环归属。HTTP Client/连接池不得跨仍在运行的事件循环共享；按事件循环隔离资源，或在不支持跨循环场景时明确拒绝并返回稳定错误。
- Runtime、ResolvedModel 句柄和 Agent/会话之间必须有明确的租约/引用关系。关闭应幂等；Runtime 关闭时先停止接收新租约，并等待或明确拒绝仍有活动租约的关闭请求，禁止提前释放仍在使用的 Client。
- ModelClient 的 chat/stream 调用协议不因此被强制增加 close/aclose；资源释放属于 Runtime/资源句柄契约。若 Spike 证明某种 Adapter 需要独立客户端生命周期，再定义独立可选生命周期接口，避免让所有调用方承担不必要的强制方法。
- 验证 Model/Provider/HTTP Client 的异步并发安全；不能证明安全时使用受控串行化或独立实例。
- 取消、超时、异常和流中断路径必须关闭响应流并释放连接；关闭 Agent 不得遗留后台任务。由 Runtime 执行最终资源释放时，必须处理取消期间的清理，避免清理任务被取消而遗留连接。
- PydanticAI 2.79.0 的基线行为：Agent async context manager 会进入静态 Model；Model 会进入 Provider；Provider 只关闭自己创建的 HTTP Client。传入外部 HTTP Client 时，外部所有者负责关闭。与 2.77.0 相比，Provider `__aexit__` 现在通过取消屏蔽保护引用计数递减和自有 Client 关闭；Agent context manager 支持嵌套进入的引用计数，并对无匹配进入的退出安全返回；Model 对 Provider 生命周期的委托语义未变。Bot 注入的外部 HTTP Client 仍由 Bot Runtime 关闭，不能因升级而转移所有权。Spike 必须以锁定版本运行回归测试，不能把最新版文档的行为直接视为锁定版本契约。
- 当前锁定组合：`pydantic-ai-slim[mcp,openai]==2.79.0`、`pydantic-graph==2.79.0`、`fastmcp==4.2.5`（其配套 `fastmcp-slim==4.2.5`）。PydanticAI 2.79.0 的 MCP extra 将 `fastmcp-slim[client]` 限制为 `<4.2.6`；上游说明 FastMCP 4.2.6 起客户端回调可能持有 Client 引用，导致保持连接的 stdio transport 无法在 Toolset 释放后正常停止（PydanticAI #15162；#15175 跟踪解除限制）。因此 BinLiAI 将 FastMCP 固定在兼容上限 4.2.5；不得单独升级 FastMCP 到 4.2.6+，除非上游解除限制并通过 MCP 生命周期回归测试。
- PydanticAI 2.78.0 调整 Capability/Workspace 的准备顺序；任何依赖 `for_run` 读取 `ctx.workspace` 的 Capability 都必须针对新顺序测试。BinLiAI 当前 Spike 应覆盖此行为，不得把 2.77.0 的顺序假设带入新基线。

#### 12.11.4 必测场景补充

- Router 解析计数为 1；同一 ResolvedModel 的多轮、工具续答和流式调用均不增加解析计数。
- 修改默认 Route、Profile 地址/协议/模型映射或刷新目录后，旧对象仍访问旧目标；显式重新获取后的新对象访问新目标。
- 同一 CredentialRef 轮换后仍访问同一目标并使用新秘密；撤销后请求失败且备用 Mock 收到零请求。
- 目标离线、认证失败、模型被删除时按原绑定报错，不发生自动切换。
- Agent/会话关闭后释放其租约；只有 Runtime 所有者关闭共享 Client/连接池。重复关闭安全；关闭后调用被拒绝。
- 两个 Agent 共享 Runtime 时，关闭其中一个不得影响另一个正在执行的请求；最后一个租约释放后 Runtime 才能关闭共享 Client。
- Runtime 在仍有活动租约时关闭，必须等待或返回明确的资源占用错误，不得提前关闭连接池。
- 不同事件循环使用隔离的 Client/Runtime；跨循环误用必须被拒绝或通过独立实例规避。
- 注入 PydanticAI Provider 的外部 HTTP Client 不得被 Agent context manager 关闭；由 Bot Runtime 关闭并验证关闭次数恰为一次。
- 并发、单请求取消、流中取消和异常中止均无资源泄漏或终态错乱。

### 12.12 UsageInfo 缺失值语义（确认决策，2026-12-08）

Provider 返回的 Token 用量必须区分“未提供”与“明确为零”，不得用默认零值伪装缺失数据。

- `prompt_tokens`、`completion_tokens`、`total_tokens` 均允许为非负整数或 `null`。
- 上游未提供的字段统一表示为 `null`；上游明确报告为 `0` 时保留 `0`。
- 不根据其他字段推算缺失值。例如只收到 `prompt_tokens=10` 时，另外两个字段保持 `null`。
- 仅当三个字段均为非空整数时，才校验 `total_tokens = prompt_tokens + completion_tokens`。
- 下游统计、展示和额度逻辑必须显式处理 `null`，不得将其隐式当作零；只有明确标记为估算值的独立逻辑才允许计算估算用量。
- 这是内部契约语义修正；当前检索未发现生产代码直接读取这些字段并依赖默认零值。新增 Adapter 必须按此规则归一化各 Provider 的 usage 响应。

验收要求：
- [ ] 完全缺失 usage 时三个字段均为 `null`。
- [ ] 部分字段缺失时，已提供字段保留原值，未提供字段为 `null`。
- [ ] 明确的零值仍为整数 `0`。
- [ ] 只有三个字段完整时才执行总量一致性校验。
- [ ] 序列化结果保留 `null`，调用方不得把未知值显示为真实零用量。


### 12.13 自定义 Header 控制字符校验（确认决策，2026-12-08）

自定义 Header 名称和值均在凭据对象构造时完成校验。Header 值拒绝所有 ASCII 控制字符（U+0000–U+001F、U+007F），包括 NUL、TAB、ESC、CR 和 LF；不只拦截 CR/LF。错误信息不得回显 Header 名称或值中的敏感内容。

验收要求：
- [ ] 所有 ASCII 控制字符均被拒绝。
- [ ] 普通可见字符 Header 值可正常通过。
- [ ] 验证错误不回显敏感 Header 名称或值。
- [ ] API Key 与自定义 Header 使用一致的 ASCII 控制字符拒绝策略。



### 12.14 本地加密密钥缺失时的失败关闭策略（确认决策，2026-12-08）

本地 Fernet 密钥与凭据密文分离保存。密钥丢失、缺失或损坏时，必须失败关闭，禁止在解密路径自动生成替代密钥。

- `decrypt_secret()` 只能读取并验证已存在的密钥；密钥文件缺失时明确报错，不创建新密钥、不修改密文。
- 当凭据存储中已有密文而密钥文件缺失时，禁止新增/更新凭据触发新密钥创建，以免新旧记录混用不同密钥。
- 凭据读取失败不得返回空字符串或空凭据冒充成功；错误信息应明确指出密钥缺失、损坏或不匹配，同时不得泄露密钥、明文凭据或密文内容。
- 删除 Profile 可以在不解密其他记录的前提下清理对应记录；不得为了删除而重建密钥。
- 恢复必须依赖原密钥备份；若原密钥无法恢复，旧密文不可恢复，产品不得承诺可找回。密钥轮换应作为独立迁移流程实现，不能通过删除密钥触发。

验收要求：
- [ ] 删除密钥后读取既有凭据明确失败，且不会重新创建密钥。
- [ ] 删除密钥后既有密文保持字节级不变。
- [ ] 删除密钥后尝试保存新凭据明确失败，既有密文不变且不生成替代密钥。
- [ ] 错误信息不包含任何凭据明文、密钥或密文。
- [ ] 原密钥恢复后，既有凭据仍可正常解密。


### 12.15 本地存储原子替换与崩溃持久性（确认决策，2026-12-08）

本地配置、凭据和密钥文件的原子写入必须同时保证文件内容与目录项变更的持久性。仅对临时文件执行 `fsync` 不足以保证 `replace`、硬链接创建或日志删除在突然断电后仍然存在。

- POSIX 平台目录创建流程：逐级创建缺失目录；每创建一级就同步其父目录；设置最终目录权限后同步该目录本身，确保首次启动创建的配置/缓存目录也具有持久性。
- POSIX 平台文件写入流程：在目标目录内创建临时文件、设置最终权限、写入并 flush、对文件执行 `fsync`、原子替换目标文件，随后对父目录执行 `fsync`。
- Windows 平台保留现有原子替换行为；目录 `fsync` helper 可按平台跳过，不改变公开存储接口。
- Profile 事务必须先持久化事务日志，再依次持久化 Profile 与 secrets 文件替换；只有两份目标文件都完成替换和目录同步后，才删除事务日志并再次同步父目录。
- 恢复过程必须幂等。恢复中断时保留事务日志；下一次访问应能重复写入两份目标文件并完成清理。
- Fernet 密钥通过硬链接发布时，链接创建后必须同步父目录；临时文件清理也应同步目录，避免遗留临时目录项。
- ConfigRepository 的并发写入由其现有跨进程文件锁串行化；不得削弱现有 API 或把锁范围缩小到单个文件替换。
- 外部 CredentialBackend 的并发安全与锁所有权需单独验证；不得在持有仓库锁时再次获取同一把非重入文件锁。

验收要求：
- [ ] 新建配置/缓存目录逐级同步父目录；权限变更后同步目录本身。
- [ ] 原子替换后同步目标父目录；POSIX 目录同步失败不得静默报告持久化成功。
- [ ] 事务日志创建/替换、Profile 与 secrets 替换、事务日志删除均按顺序持久化。
- [ ] 在 Profile 已替换而 secrets 替换中断时，事务日志保留；再次恢复后两份文档一致且日志清除。
- [ ] 重复执行恢复结果一致，不重复丢失或覆盖新事务。
- [ ] 密钥硬链接发布后同步父目录；并发创建不会返回未发布的临时密钥。
- [ ] 多线程并发保存不同 Profile 后，所有 Profile 和各自凭据均完整保留。
- [ ] 测试覆盖中断恢复与并发写入；跨进程行为由文件锁契约和 CI 环境验证。

### 12.16 独立凭据后端并发与跨资源一致性（确认决策，2026-12-08）

`CredentialBackend` 公共协议继续保持 `get_secret`、`set_secret`、`delete_secret` 三个方法，不强制第三方实现增加锁或事务方法。

- `EncryptedFileCredentialBackend` 必须使用与数据文件绑定的 sidecar lock 文件，在锁内完成读取、修改、原子写入的完整 read-modify-write 周期；锁必须由操作系统文件锁实现，以便多个实例和多个进程共享同一互斥边界。
- `get_secret`、`set_secret`、`delete_secret` 均使用同一把后端锁。只锁 `_write` 不足以防止两个调用先读取同一旧版本、再依次覆盖对方更新。
- `ConfigRepository` 的默认文件后端锁范围同时持有 Profile 仓库锁与凭据 sidecar 锁；锁顺序固定为 Profile lock → CredentialBackend lock。内置后端的嵌套锁调用使用线程级重入计数，避免 `get_credentials()` 在仓库锁范围内再次获取同一把文件锁。后端不得回调仓库操作，避免锁反转。
- 注入的 `EncryptedFileCredentialBackend` 只有在数据文件路径和密钥文件路径均与 ConfigRepository 默认路径一致时才作为内置文件后端；若共用 `secrets.json` 却使用不同密钥文件，构造时必须拒绝，防止仓库事务覆盖外部密文。不同路径的注入后端按外部 CredentialBackend 处理。
- 注入的自定义/第三方 `CredentialBackend` 仍保持原协议兼容。其并发安全由该后端自身负责；ConfigRepository 的仓库锁只保护同一仓库实例/同一锁文件下的仓库入口，不能替代第三方后端对其独立调用者的同步。
- 外部凭据后端与本地 Profile JSON 是两个独立资源，现有异常回滚只能处理进程仍在运行且能捕获异常的情况。突然断电/进程被强制终止时，可能出现凭据已更新但 Profile 未提交，或 Profile 仍存在但凭据已删除。V1 不得把该路径描述为跨资源原子事务；后续如需强一致性，必须设计不泄漏明文的持久操作日志/恢复协议，或由后端提供可选事务扩展，并明确第三方后端的能力降级行为。
- 本地加密文件后端的并发写入不改变既有 `secrets.json` 数据格式，也不改变第三方 CredentialBackend 的必需方法。

验收要求：
- [ ] 两个独立 `EncryptedFileCredentialBackend` 实例并发写入同一文件时，不丢失不同 key 的更新。
- [ ] 并发读写和删除使用同一 sidecar 文件锁，不产生半写入 JSON 或 read-modify-write 覆盖。
- [ ] 后端锁超时按明确错误向调用方传播，不静默跳过写入。
- [ ] ConfigRepository 与内置文件后端的锁顺序固定，不发生自锁/死锁；直接后端写入不能绕过仓库持有的凭据锁。
- [ ] 注入的文件后端路径与仓库路径不匹配时按外部后端处理；共享 secrets 路径但密钥路径不匹配时明确拒绝。
- [ ] CredentialBackend Protocol 的三个既有方法签名保持不变。
- [ ] 文档明确外部后端与 Profile 元数据当前不具备进程崩溃级跨资源原子性；不得把异常回滚等同于崩溃恢复。
- [ ] 对第三方后端不增加强制方法，外部并发/事务能力以其实现契约为准。

### 12.17 本地加密密钥备份与恢复（实施决策，2026-12-08）

本地密钥备份采用**用户主动导出、口令加密、显式恢复**的方式。禁止自动生成明文密钥副本、自动上传云端或把备份写入 Git 仓库。

- 备份文件只包含当前 Fernet 密钥及版本化 KDF/加密元数据，不包含 Profile、凭据明文或密文。
- 使用 `scrypt`（固定受支持参数 N=16384、r=8、p=1，随机 16-byte salt）从用户口令派生 32-byte 密钥，再使用 Fernet 加密原始 Fernet key。KDF 参数必须由实现固定并校验，不接受备份文件任意指定高资源参数。
- 备份口令不保存、不记录日志、不写入配置；口令至少 12 个字符，建议使用 16 个以上字符的长口令/随机词组。
- 备份文件使用版本化 JSON 格式；文件通过同目录临时文件、文件 `fsync`、原子发布和父目录 `fsync` 写入，POSIX 权限为 0600。默认不覆盖已有备份文件，避免误覆盖唯一可用备份。
- 恢复仅允许在本地密钥文件缺失时执行；已有密钥时拒绝覆盖。错误口令、备份损坏、未知版本或不匹配的备份不得创建或修改密钥。
- 恢复前必须在内存中用候选密钥验证当前 `secrets.json` 中所有现存非空密文；全部验证通过后才原子发布密钥。这样可阻止把其他配置目录的有效备份误恢复到当前数据上。
- 备份导出和恢复通过 ConfigRepository 的仓库锁串行执行，并先完成事务日志恢复。仅内置文件凭据后端支持该本地密钥备份流程；第三方 CredentialBackend 的密钥备份由其自身定义。
- 用户必须把备份文件复制到独立安全位置。备份与原配置位于同一磁盘不能抵御磁盘损坏或设备丢失。
- PRD-07 全局备份如需实现内置凭据可恢复，必须将本节产生的口令加密密钥备份作为独立受保护资源纳入 Manifest；不得把 Fernet key 明文合并进总备份。恢复时仍执行本节“仅密钥缺失时恢复、发布前验证全部密文”的规则，并遵循 PRD-00 第 12.15 节。
- 第三方 CredentialBackend 不因 ConfigRepository 能读取/写入凭据就自动纳入全局备份；没有该后端专用、经验证的备份适配器时，Manifest 必须标记外部依赖，不能声称凭据已备份。
- 密钥轮换不等同于备份恢复。轮换必须单独设计跨全部密文的重加密事务、崩溃恢复和旧密钥处置；本阶段不自动轮换、不在恢复失败时生成替代密钥。

验收要求：
- [ ] 正确口令可解密备份；错误口令、损坏内容和未知版本均明确失败。
- [ ] 备份文件不包含明文 Fernet key、API Key 或自定义 Header；口令不进入日志/异常。
- [ ] 备份文件以 0600 权限原子创建，默认不覆盖已存在的备份。
- [ ] 恢复只在 key 缺失时允许；已有 key 时拒绝覆盖。
- [ ] 恢复前验证当前所有非空密文；来自其他 Profile 数据集的错误密钥备份不得发布。
- [ ] 验证通过后恢复原密钥，既有 API Key/Header 全部可解密。
- [ ] 错误口令、无效备份或密文不匹配时，key 文件保持缺失、secrets 文件字节不变。
- [ ] 导出/恢复操作遵循仓库文件锁和事务恢复顺序。
- [ ] 密钥轮换仍标记为独立待实现项，不得伪装成备份恢复能力。

### 12.18 本地 Fernet 密钥轮换与可恢复重加密（实施决策，2026-12-08）

密钥轮换仅适用于内置 `EncryptedFileCredentialBackend`。轮换必须把现有所有密文迁移到新密钥，并通过事务日志处理进程崩溃；禁止只替换 `fernet.key` 而不重加密数据。

- 轮换在 ConfigRepository 的仓库文件锁内执行，先恢复已有事务，再读取当前密钥和完整 `secrets.json`。
- 在内存中用旧密钥解密全部非空凭据，再用新密钥重新加密；任一记录损坏或无法解密时，整个轮换不得开始发布。
- 事务日志包含 Profile 快照、新密钥加密后的完整 secrets 文档，以及轮换元数据：旧/新密钥 SHA-256 指纹、由旧密钥加密的新密钥、由新密钥加密的旧密钥。日志不得包含任何未加密的原始密钥或凭据明文。
- 提交顺序：先持久化轮换日志；再持久化 Profile 和新密钥密文文件；随后原子替换密钥文件并同步父目录；最后删除日志并同步父目录。
- 恢复时根据当前密钥指纹识别处于旧密钥还是新密钥阶段，并使用交叉加密的密钥材料验证另一密钥；未知密钥、日志损坏或新密文验证失败时必须失败关闭并保留日志。
- 恢复必须幂等：密文文件已替换但密钥尚未替换时，使用旧密钥恢复新密钥并继续；密钥已替换但日志未清理时，验证新密文并完成清理。
- 轮换完成后，旧备份不再匹配新密文；用户必须重新创建并异地保存新密钥备份。恢复流程会验证所有现存密文，因此旧备份不得被错误接受。
- 第三方 CredentialBackend 的密钥轮换由该后端自身定义；不增加 Protocol 的必需方法。

验收要求：
- [x] 轮换成功后 API Key、Header 等所有凭据均可读取，密文已使用新密钥。
- [x] 任一旧密文损坏时轮换拒绝开始，原密钥和 secrets 文件保持不变。
- [x] 在日志持久化后、Profile 写入后、secrets 写入后、密钥替换后、日志清理前模拟中断，重启恢复均可完成且不丢失凭据。
- [x] 轮换日志不含原始密钥或凭据明文，旧/新密钥材料仅以交叉加密形式存在。
- [x] 当前密钥指纹与日志不匹配时失败关闭，不覆盖文件、不清理日志。
- [x] 轮换恢复重复执行幂等；完成后事务日志清除。
- [x] 轮换完成后旧密钥备份不能恢复到新密文数据；新备份可恢复。
- [x] 第三方 CredentialBackend Protocol 保持三个既有方法签名不变。

### 12.19 Provider 配置与凭据参与全局快照（2026-12-08）

ConfigRepository 必须作为 PRD-00 第 12.15 节的 Snapshot Adapter 参与全局备份/恢复；本节不改变既有 CredentialBackend 公共必需方法。

- 内置文件后端建立快照时，使用现有锁顺序 Profile lock → CredentialBackend sidecar lock，先完成待恢复事务，再在同一锁边界内取得 Profile JSON、secrets 密文和对应配置版本/摘要。不得在锁外分别复制两个活动文件。
- 快照不包含 Fernet key 明文。若用户选择可恢复凭据，独立生成/引用 PRD-02.17 的口令加密密钥备份，并在 Manifest 中绑定密钥备份 ID/摘要及 secrets 快照摘要；恢复必须验证所有密文后才能发布 key。
- Config/Profile 与内置 secrets 文件之间的本地事务日志必须在快照前恢复到稳定状态；若日志损坏或无法恢复，快照等级不得为 `CONSISTENT`。
- 第三方 CredentialBackend 没有可选 Snapshot Adapter 时，不得调用其三个基础方法拼凑“快照”；将其标记为外部依赖/未纳入资源。不得为了完成全局备份而新增 CredentialBackend 必需方法或破坏第三方实现兼容。
- 恢复时先在隔离暂存区验证 Profile、secrets、密钥备份和配置引用；不得覆盖当前活动 Profile 或 key。只有完整验证通过且切换活动数据根时，才允许恢复为活动配置。
- 验收必须覆盖 Profile 更新与凭据更新并发时的快照一致性、事务日志待恢复时拒绝/先恢复、密钥备份不匹配、外部后端未纳入和重复恢复。



### 12.20 Provider 并发请求取消隔离（确认决策，2026-12-08）

Provider Runtime、ResolvedModel 与共享 HTTP Client 可以服务多个并发请求，但每个请求拥有独立取消范围。遵循 PRD-00 第 12.16 节：**取消一个请求不得自动取消其他并发请求，也不得提前关闭仍被其他请求使用的共享资源。**

- 每个 chat/stream 调用的取消只作用于该调用及其独占响应流；不得因同一 ResolvedModel、Agent、会话或 Runtime 中另一个请求被取消/超时/失败而级联取消。
- 只有明确声明的请求组/会话组自动取消策略，才能取消多个请求；默认关闭，且必须记录策略与目标范围。
- 单请求取消必须传播 `asyncio.CancelledError`，在 finally/受控清理路径关闭该请求的响应流；不得把它转换成 `StreamInterruptedError`、ProviderConnectionError 或可重试错误。
- 单请求清理不得关闭共享 HTTP Client/连接池；共享资源由 Provider Runtime 按租约和所有权规则统一释放。
- Adapter/Runtime 不得因为新请求开始、同一会话发起下一轮请求、一个请求超时或一个流中断，就擅自取消其他仍运行的请求。

必测场景：

- [ ] 同一 ResolvedModel 同时运行请求 A、B；取消 A 后 B 正常完成，B 的响应流与连接保持可用。
- [ ] A 超时或发生断流时，B 不收到取消信号，且不会被自动重试/重新路由。
- [ ] A 的 finally 清理只关闭 A 的响应流，不关闭共享 HTTP Client。
- [ ] 明确配置的组级自动取消只影响组内目标请求，不影响组外请求。
- [ ] Runtime 只有在不再有活动请求/租约且由所有者执行关闭时，才关闭共享 Client。
- [ ] 调用方取消始终以 `asyncio.CancelledError` 传播；意外断流才映射为 `StreamInterruptedError`。

### 12.21 Agent Runtime Adapter 与模型 Provider Adapter 的边界（2026-12-08）

T3 Code 的 ACP Provider 接入展示了外部 Agent Runtime 的适配方式。该类协议与本文件的模型 Provider 协议不是同一层，必须保持分离。

- **Model Provider Adapter：** 发送 Bot 的 ModelRequest，归一化模型响应/流事件、Usage 和错误；只负责模型服务 API。
- **Agent Runtime Adapter：** 启动/连接外部 Agent Runtime，管理其会话、工具/命令、进程生命周期、能力和权限请求；不能伪装成普通模型 HTTP Provider。
- **V1 不新增 ACP 依赖。** 先完成 Bot 自有 Agent 主路径和现有 Provider Adapter。ACP 仅作为未来接入 Claude Code/Codex 等外部 Agent 的候选标准，需独立 ADR。
- 若未来实现 ACP Adapter，应支持明确的协议版本协商和兼容矩阵；对 Registry/第三方 Agent 的来源、版本、许可证、摘要和安装目录进行验证；本地命令参数必须按参数数组传递，禁止 shell 字符串拼接和隐式展开。
- Agent 进程权限由 Bot 的 Principal/Policy/Approval 控制。Agent 自己的“批准模式”不能替代 Bot 的执行端授权；不得把 Agent 进程内的凭据库与 Bot CredentialBackend 混为一谈。
- Agent 连接断开、登录变更或进程退出时，必须定义会话历史保留、活动任务状态、资源租约和恢复行为；不能默认取消其他并发任务。

验收要求（仅未来 ACP 专项适用）：
- [ ] ACP v1/v2 或后续版本协商有可测试的兼容矩阵。
- [ ] 参数数组、路径白名单、环境变量、进程权限和超时策略通过测试。
- [ ] 未登记/不可信 Agent 不能读取 Bot 主凭据或越权访问工作区。
- [ ] Agent 能力声明不等于权限授予；每次敏感动作由 Bot Policy/Approval 复核。
- [ ] 与 Model Provider Adapter、TaskPackage、Worker 和 Application API 的契约边界清晰。


### 12.22 Provider 能力真实性、实例隔离与协议回放（T3 Code 参考，2026-12-08）

T3 Code 的 Provider 专项文档进一步明确：Provider 适配器不仅要归一化请求，还必须诚实声明上游能力、隔离 Provider 实例状态，并用真实协议记录验证编排语义。Bot 采用以下约束：

- **能力只声明真实支持项：** fork、rollback、steering、subagent、approval、usage、stream resume 等能力必须由 Adapter 根据上游协议/运行时真实能力声明；上游不支持时标记 unsupported 或降级，不得用模拟行为伪造支持。
- **权限不做假兼容：** 不得通过自动批准、吞掉审批请求或扩大默认权限来模拟上游缺失的权限模式。无法安全映射时明确拒绝或降级到更受限模式。
- **实例状态按 Profile 隔离：** 同一协议/Driver 下的不同账户、凭据、模型目录、会话状态和缓存必须按 ProviderProfile/实例作用域隔离；禁止只按 Driver 类型共享可变状态。不得继承未由该实例配置的环境凭据。
- **协议遵循与专用扩展分离：** 通用 ACP（未来专项）严格遵循公开协议；不能因某个第三方 Agent 的偏差在通用 Adapter 中增加私有分支。确有必要的厂商专用能力必须独立适配并经过 ADR。
- **状态必须来自协议事实：** 启动阶段、Usage、额度重置、审批选项和会话状态必须来自上游明确事件/响应，不得用定时器或 UI 猜测。
- **健康探测保持被动：** 后台模型目录/状态探测不得意外启动会话、MCP Server、Hook、登录流程或执行用户脚本；重型探测只在用户显式刷新/配置时执行。
- **真实协议回放：** 对可获取的真实 Provider transcript 建立脱敏 fixture，回放时经过真实 Adapter、Orchestrator 和状态投影；手写协议帧仅用于纯逻辑/边界测试，不能替代真实协议兼容性验证。
- **终态完整性：** 完成、取消、Provider 错误、进程退出等所有终态都必须结算挂起工具调用、审批请求和流状态。取消必须遵循 PRD-00/12.16 与本文件/12.20，不得因 Provider 内部早停缺陷而误取消其他请求。
- **路径与资源边界：** 对符号链接工作区、外部上传附件、会话级 MCP Server 和 Provider 子进程分别测试；附件不得为了绕过 Provider 沙箱/审批而复制进项目工作区。

必测场景：

- [ ] 两个相同 Driver、不同 Profile/账户并发运行，凭据、缓存、会话和模型目录完全隔离。
- [ ] 上游未支持的能力被明确标记，不会在 UI/API 中宣称可用。
- [ ] 不支持权限模式时不会自动批准或扩大权限。
- [ ] 健康探测不会启动用户会话、Hook、MCP Server 或登录流程。
- [ ] 至少一个真实脱敏协议 transcript 经过 Adapter + Orchestrator + Projection 回放。
- [ ] 完成、取消、错误和进程退出均能结算所有挂起请求/工具调用。
- [ ] 符号链接工作区和附件路径不会突破工作区/审批边界。

### 12.23 Agent Conversation 历史与持久化边界（实施状态，2026-12-16）

本节记录 PRD-02 当前 Agent 会话主路径的实现状态。它描述的是模型对话上下文的保存与恢复，不等同于 PRD-03 的 Task/Run/Event 领域数据库。

**当前实现：**

- `BotApplication` 默认创建 `SQLiteConversationStore`，数据库位于 ConfigRepository 的配置目录下的 `conversations.sqlite3`；也允许通过构造参数注入其他 PydanticAI `ConversationStore` 实现。
- `open_session(route, conversation_id=...)` 只在打开会话时解析一次模型路由。指定已有 ID 时从 Store 加载 Conversation；指定但尚不存在时创建该 ID；未指定时创建新会话。
- `AgentSession.run()` 和 `run_stream()` 自动传递当前 Conversation。单个 AgentSession 的回合串行化，等待中的流式回合在取得 turn lock 后才读取最新 Conversation，避免排队时使用过期历史。
- 成功回合保存完整 Conversation。PydanticAI AgentRunError、取消状态及 `capture_run_conversation()` 可提供的部分状态会在错误/取消路径尝试保存；取消仍按原语义传播。
- 持久化失败后，当前 AgentSession 停止接受新回合，避免以旧历史重复执行可能已有副作用的工具。调用方应重新打开会话，并从最后一次成功提交的 Store 状态恢复。
- SQLite Store 使用版本化 schema（当前版本 1）、父链式追加记录、revision 乐观并发检查和事务提交；并发 revision 冲突显式失败，不静默覆盖。
- POSIX 环境下数据库目录/文件权限分别设为 0700/0600；SQLite 使用 WAL、外键约束和 FULL synchronous。该机制属于本地访问控制，不是静态数据加密。

**安全与恢复边界：**

- Conversation 内容目前以 SQLite 本地文件权限保护，**尚未实现静态加密**。不得将“凭据加密”或 Fernet 密钥轮换描述成会话数据库也已加密。
- 默认 scope 为 `local-user`，这是当前单机应用的隔离标签，不是已完成的多用户身份认证或租户授权系统。
- 当前会话记录尚未与 Task、TaskRun、RunAttempt、TaskStep 或 TaskEvent 建立正式外键/事务关联；不得把 ConversationStore 的提交视为任务事件的原子提交。
- 目前没有据此宣称已完成会话保留/自动清理策略、用户可见导出/删除流程、全局备份一致性适配、跨设备同步或数据库灾难恢复演练。
- 不得在恢复失败时自动重放工具调用。工具副作用的幂等、补偿与 OUTCOME_UNKNOWN 由 PRD-03/04 定义。

**验收记录：**

- [x] 应用重启后使用同一 conversation_id 打开会话，下一轮模型请求包含此前 user/assistant 消息。
- [x] 单个会话的排队流式回合使用前一回合提交后的最新历史。
- [x] 普通工具异常和流式取消路径有部分 Conversation 保存回归测试。
- [x] SQLite revision 冲突由 Store 显式拒绝；持久化失败后当前 session fail closed。
- [ ] 会话静态加密、密钥管理和崩溃恢复专项。
- [ ] 会话保留/删除/导出、备份与恢复策略。
- [ ] 与 PRD-03 Task/Run/Event 的关联及跨领域一致性策略。
- [ ] 多进程/多实例竞争、磁盘满、I/O 故障和长时间高并发专项验收。

