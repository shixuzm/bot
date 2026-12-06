# PR-2：Provider 注册表与协议抽象计划

> 状态：计划已确认，尚未开始实现、测试或验收。  
> 基线：PR-1 正式完成；PR-2b 相关代码即使已存在于 `main`，仍视为实验性代码，未通过独立验收前不得视为已完成或作为 PR-2 的强制前置条件。

## 1. 目标

建立稳定、可扩展、厂商中立的 Provider 接入层，使 Bot 能通过统一内部接口接入不同模型服务，并为后续任务审查、Worker 分发和桌面应用提供稳定边界。

核心原则：

**内部接口统一，外部接口优先采用兼容性强的开放协议；厂商专有协议通过独立 Adapter 接入。**

PR-2 首期正式实现 OpenAI Chat Completions 兼容协议。其他协议可以定义扩展点，但不得在没有实现和测试的情况下宣称可用。

## 2. 长期接口与兼容性原则

### 2.1 外部接口选择顺序

1. 开放标准、跨厂商且有多个独立实现的协议。
2. 被多个服务商和自建网关支持的事实兼容协议。
3. 厂商官方专有协议，通过独立 Adapter 提供。
4. 单一项目自定义协议，仅在确有必要时采用。

具体技术优先选择：

| 领域 | 优先方案 | 约束 |
| --- | --- | --- |
| 网络传输 | HTTP / HTTPS | 不绑定单一云厂商传输层 |
| 数据格式 | JSON | 内部使用自有类型模型 |
| 流式传输 | SSE（适用时） | 解析与协议适配隔离 |
| 认证 | Bearer Token | 同时允许服务端要求的自定义 Header |
| 通用模型调用 | OpenAI Chat Completions 兼容接口 | 作为首期通用接入路径，不假定所有实现完全一致 |
| 模型列表 | 兼容 `/v1/models` 的目录端点 | 可选能力，不是模型调用前置条件 |
| 扩展方式 | Adapter / Registry | 新协议不应侵入 Agent 核心 |

OpenAI 兼容表示请求格式具有兼容性，不代表所有服务对工具调用、图片、推理参数、流式事件和错误格式的行为完全一致。必须通过能力声明和兼容性测试识别差异。

### 2.2 不绑定单一厂商

- Provider 核心不得要求某一家厂商 SDK 才能运行。
- 优先使用通用 HTTP 客户端；如使用厂商 SDK，必须封装在独立 Adapter 内。
- 不得将厂商 SDK 的请求、响应或异常对象泄漏到 Agent 内部接口。
- Provider 必须支持自定义 Base URL。
- 支持 API Key、用户自定义 Header、超时和必要的路径配置。
- 服务商 API 变更应尽可能限制在对应 Adapter 内。
- 不得为了抽象而实现 PR-2 范围外的网关、Key 池、限流、熔断或负载均衡。

### 2.3 兼容模式与原生模式

一个 Provider Profile 可以选择通用兼容协议或厂商原生协议。协议选择必须明确记录，不能根据 Provider 名称隐式猜测。

同一服务可以提供多个协议入口时，允许建立不同 Profile 指向同一服务地址，但每个 Profile 的协议和模型配置必须明确。

### 2.4 能力差异处理

- 能力状态统一为 `UNKNOWN`、`SUPPORTED`、`UNSUPPORTED`。
- 不得仅凭模型名称推断能力。
- 不得把“协议支持”误认为“服务端实现完整支持”。
- 不支持的参数应按明确策略拒绝或安全省略，不得静默伪造成功。
- 未知能力保持 UNKNOWN。
- 目录接口不可用时，仍允许调用用户已明确配置的模型。
- 不同能力字段分别记录来源和更新时间。

## 3. 领域模型与职责边界

| 概念 | 职责 |
| --- | --- |
| Provider Profile | 用户配置的服务入口：名称、Base URL、协议、凭据引用、默认模型、请求设置 |
| Protocol | 外部通信协议标识，不代表服务商身份 |
| Adapter | 实现某种协议的请求构造、响应解析、流式处理和错误映射 |
| Provider Registry | 注册、查找和创建 Adapter |
| Provider Factory | 根据 Profile、Registry 和凭据构造内部模型客户端 |
| Model Catalog | 获取、规范化和缓存模型目录 |
| Model Metadata | 内部统一模型描述和能力信息 |
| Capability Resolver | 合并不同来源的能力信息及用户覆盖 |
| Agent | 只依赖内部统一模型接口，不直接判断厂商协议 |

Provider Factory 不负责额度计费、任务调度、Worker 分发、群聊或 UI。

## 4. 开发切片

### PR-2.1：统一接口定义

交付：

- Provider Profile 和协议标识。
- Provider Adapter 抽象接口。
- 内部统一模型调用接口。
- Model Metadata 与能力状态。
- 统一异常类型和类型标注。

建议错误分类：ProviderNotFound、UnsupportedProtocol、InvalidConfiguration、AuthenticationError、ConnectionError、RequestTimeout、ModelNotFound、ModelCatalogError、ProviderResponseError。

验收：

- Provider、Protocol、Adapter 职责分离。
- 核心接口有完整类型标注和文档。
- 不存在循环依赖。
- 内部接口不暴露厂商 SDK 类型。
- 敏感字段不会被普通模型序列化或日志意外输出。

### PR-2.2：Provider Registry

交付：

- Adapter 注册、查询和协议发现。
- 重复注册检测及明确策略。
- 未注册协议错误处理。

验收：

- Mock Adapter 可注册并按协议检索。
- 重复注册行为确定且有测试。
- 未注册协议返回可识别异常，不导致进程崩溃。
- Registry 不依赖具体 Provider 名称。

### PR-2.3：OpenAI Chat 兼容 Adapter

首期唯一正式实现。

交付：

- 普通文本请求。
- 流式响应。
- 自定义 Base URL。
- API Key 和自定义 Header。
- 模型 ID、请求超时。
- 认证、网络、超时、服务端错误映射。

验收：

- 可连接符合兼容契约的测试服务。
- 请求和响应解析有单元及契约测试。
- 流式事件可正确解析，结束和错误状态可识别。
- 服务端错误不会被误报为成功。
- API Key 不进入日志、异常文本或测试快照。

OpenAI Responses、Anthropic Messages、Gemini Native 在本 PR 仅保留扩展点或协议标识；未完成独立实现和测试前不得标记为可用。

### PR-2.4：Provider Factory

交付：

- 从 Profile 读取协议。
- 校验必要配置。
- 从 Registry 取得 Adapter。
- 安全取得凭据。
- 创建内部统一模型客户端。

验收：

- 仅凭有效 Profile 即可创建客户端。
- Agent 不需要自己判断协议或读取 API Key。
- 不支持协议、无效配置和缺失凭据有明确错误。
- Factory 不承担任务调度、额度管理或故障转移。

### PR-2.5：模型目录与元数据规范化

建议统一字段：

| 字段 | 说明 |
| --- | --- |
| provider_id | 所属 Provider Profile 标识 |
| model_id | 服务端原始模型 ID |
| display_name | 展示名称 |
| context_window | 上下文长度，可为空 |
| max_output_tokens | 最大输出长度，可为空 |
| tool_use | 工具调用能力状态 |
| image_in | 图片输入能力状态 |
| reasoning | 推理能力状态 |
| reasoning_levels | 已知推理等级 |
| field_sources | 各字段的数据来源 |
| fetched_at | 获取时间 |

验收：

- 模型以 Provider Profile + model_id 唯一定位，避免不同服务同名模型冲突。
- 保留服务端原始模型 ID。
- 缺失字段不编造，未知能力为 UNKNOWN。
- 模型目录获取失败不阻断已配置模型调用。
- 保留最近一次成功目录数据；刷新失败时明确标注数据陈旧状态。
- `/v1/models` 不可用或不兼容时，允许用户手动指定模型。

### PR-2.6：能力解析与覆盖

来源优先级：

1. 用户手动覆盖。
2. Provider 官方元数据或明确可信的服务端能力声明。
3. 远程模型目录。
4. UNKNOWN。

验收：

- 每个能力字段独立记录来源和时间。
- 用户覆盖不会被目录刷新覆盖。
- 删除用户覆盖后可回退到自动来源。
- 未知值不会被自动提升为支持。
- 来源优先级和冲突处理有自动化测试。

### PR-2.7：自动化测试、文档和审查

交付：

- Registry、Adapter、Factory、Catalog、Capability 的测试。
- Mock HTTP 服务和协议契约测试。
- 流式响应测试。
- CI 自动运行测试及基础代码检查。
- Provider 配置、扩展 Adapter 和兼容限制文档。

验收：

- 核心测试不需要真实 API Key 或真实模型服务。
- 使用至少两个独立 Mock 服务端实现验证同一 OpenAI Chat 兼容客户端，覆盖不同 Base URL、Header 和细微行为差异。
- 覆盖认证失败、超时、连接失败、服务端错误、畸形响应和流中断。
- 所有核心测试通过；不得通过跳过失败测试来获得绿色结果。
- CI 运行成功。
- 文档与实际实现一致。
- 最终代码审查无未解决阻断级问题。

## 5. 建议目录结构

以下为目标结构，实施前需结合现有源码审查，避免重复造轮子或不必要迁移：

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
│   └── ...
└── tests/
    └── providers/
        ├── test_registry.py
        ├── test_factory.py
        ├── test_openai_chat.py
        ├── test_catalog.py
        └── test_capabilities.py
```

## 6. PR-2 总体验收清单

- [ ] Provider、Protocol、Adapter 职责清晰。
- [ ] 内部模型接口不暴露厂商 SDK 类型。
- [ ] Registry 注册、查询、重复检测和异常处理通过测试。
- [ ] OpenAI Chat 兼容 Adapter 完成普通与流式请求。
- [ ] 自定义 Base URL、Header、凭据和超时可用。
- [ ] 至少两个独立 Mock 服务端验证兼容接入。
- [ ] Factory 能根据 Profile 创建统一客户端。
- [ ] Agent 不直接管理协议和凭据。
- [ ] 模型目录规范化并允许手动模型 ID。
- [ ] 目录失败不阻断已配置模型调用。
- [ ] 能力状态、字段来源和用户覆盖正确。
- [ ] 日志、异常和序列化不会泄露凭据。
- [ ] 核心测试无需真实 API Key。
- [ ] CI 测试与基础代码检查通过。
- [ ] 文档与实现一致。
- [ ] 最终审查无阻断级问题。

**全部满足且审查通过后，才能将 PR-2 标记为正式完成。** 计划文档提交、代码开发完成、测试通过和 PR 合并是不同状态，不得混为一谈。

## 7. 明确不在 PR-2 范围

- PR-2b 本地加密配置存储的正式验收。
- OpenAI Responses、Anthropic Messages、Gemini Native 的完整适配器实现。
- 自动故障转移、负载均衡、限流熔断。
- 额度、计费和成本管理。
- 任务包、人工审查、Worker、群聊、结果汇聚、桌面 UI、远程 Worker。

## 8. 开源参考与许可证规则

每个开发切片开始前，按实际问题调研 GitHub 和 Gitee 项目。至少核查仓库存在性、最近维护情况、许可证、关键源码、测试覆盖和依赖引入成本。优先参考官方 SDK/协议文档及成熟项目的抽象方式。

参考不等于复制。任何第三方代码复制或依赖引入前，必须检查许可证及其义务，并在项目中保留必要声明。不得仅凭 README 或搜索摘要认定实现可靠。

## 9. 开发执行规则

0. 所有正式开发和发布以 `main` 为唯一长期分支；允许按需创建临时测试分支隔离验证，测试结束后先保存必要报告并检查未提交/未保存改动，确认无须保留后自动删除，最终检查远程分支仅剩 `main`。若存在尚未保存的有效修改，禁止直接删除。

1. 严格按 PR-2.1 至 PR-2.7 顺序推进，不跳阶段。
2. 每个切片先审查现有代码和相关开源实现，再确定改动。
3. 每个切片完成后运行对应测试并记录结果。
4. 未实际运行的测试不得标记通过。
5. 不把 PR-2b 实验性代码视为 PR-2 已完成。
6. 本计划文档提交不代表 PR-2 开始实现或完成验收。
