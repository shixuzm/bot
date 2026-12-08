# ADR-001：采用 PydanticAI 原生 OpenAI-compatible Provider

- **状态：** Accepted（架构选型已接受；生产集成验收仍有门槛）
- **日期：** 2026-12-08
- **适用范围：** Bot Python Agent Runtime / PRD-02.3-A
- **关联计划：** [PRD-02](PRD-02.md) §12.9–12.11

## 背景

Bot 已有自己的 `ModelClient`、`ProviderAdapter` 和 `AdapterRegistry` 契约；Agent 编排层采用 PydanticAI。PydanticAI 同时提供原生 OpenAI-compatible Model/Provider。若不明确两者的职责边界，容易让一部分 Agent 请求经过 PydanticAI 原生 Provider，另一部分经过 Bot 自定义 Model → ModelClient → Adapter，最终形成双入口、两套重试/流解析/错误映射和资源管理。

当前代码事实：

- Bot 的 ModelClient/ProviderAdapter/Registry 是内部契约与注册基础，尚未构成 Agent 的生产模型调用路径。
- PydanticAI 原生 OpenAI-compatible 测试基准已覆盖普通请求、工具调用/续答、流式文本、Usage、超时、错误、取消和外部 Client 生命周期。
- 新增集成 Spike 已使用真实 `ConfigRepository`、`ProviderProfile` 和本地加密凭据仓库验证凭据注入、API Key 轮换/撤销及目标快照。
- `hello_agent.py` 已改为只读取旧配置，不创建 SDK Client，也不发起模型请求。

## 决策

**选择方案 A：PydanticAI 原生 OpenAI-compatible Model/Provider 作为 Agent Runtime 唯一模型执行路径。**

1. PydanticAI Agent 负责 Agent 编排、工具执行与调用生命周期；Agent 业务逻辑只持有 Bot 创建的 PydanticAI Model，不直接创建或调用 OpenAI SDK Client。
2. `bot.application.agent_runtime.AgentRuntime` 是应用层唯一会话入口：它只在 `open_session()` 时解析一次 Route，创建绑定固定 ResolvedModel 的 AgentSession；单次 run/stream 不允许覆盖 model。
3. Bot 负责 Profile/Route 校验、模型解析、凭据边界、安全策略、目标快照、Provider Runtime 和资源生命周期。受控 SDK 集成代码位于 `bot.integrations.pydantic_ai_runtime`；通用 `providers` 契约层保持厂商中立，不得反向依赖 PydanticAI/OpenAI SDK。
3. 对 OpenAI Chat-compatible 目标，由 Bot 在模型获取阶段基于已验证的 Profile/ResolvedModel 创建 `OpenAICompatibleProvider` 与 `OpenAIChatModel`。内置 Provider 与外部 OpenAI-compatible Gateway 复用同一协议实现；目标地址和模型映射由 Bot 固定。
4. Route 只在模型获取/解析阶段选择一次。ResolvedModel 生命周期内固定目标 Profile、Base URL、协议和 model_id；普通调用、工具续答和流式调用均复用同一 Model/Provider，不在每轮请求重新路由。
5. API Key 通过受控凭据回调在请求时读取。OpenAI Python SDK 3.65.0 的 `AsyncOpenAI` 支持异步 API-key provider；凭据撤销/缺失时回调必须失败关闭。秘密不得进入 Agent Prompt、ResolvedModel 普通字段、日志、repr 或异常。
6. `bot.integrations.pydantic_ai_runtime.ProviderRuntime` 是外部 HTTP Client 的唯一所有者。注入 PydanticAI Provider 的外部 Client 不转移所有权给 Agent/Model；Agent context 退出不得关闭仍由 Runtime 或其他 Agent 使用的 Client。Runtime 以目标快照为池键管理引用租约，最后一个租约释放后关闭 Client；单个 Runtime 绑定一个事件循环，跨循环复用明确拒绝。
7. Bot 的 ModelClient/ProviderAdapter 不作为方案 A 的 Agent 必经调用层。可以保留其内部契约，供独立消费者或未来明确批准的其他协议使用，但不得再建立第二条 Agent 模型出站路径。
8. 不为方案 A 另行实现一套 HTTP/SSE 请求、重试和错误解析运行时；只有 PydanticAI 原生 Provider 无法满足经验证的明确协议/安全要求时，才可通过新 ADR 评估方案 B。

## 未选择方案

方案 B（PydanticAI 自定义 Model → Bot ModelClient → Bot Adapter）当前不实施。它会要求 Bot 契约完整承载工具调用、工具结果、多内容部件、结构化输出和流式工具增量；当前纯文本契约尚不具备这些字段。不得把工具调用 JSON 塞入普通文本字段，也不得让 A/B 两条路径并行或作为隐式自动回退。

只有方案 A 被可重复测试证明无法满足一项明确且不可规避的协议/安全要求时，才允许提出新 ADR，记录失败证据、契约扩展和迁移成本，再决定是否替换 A。

## 资源与凭据约束

- Profile 元数据与秘密分离；Provider Runtime 通过 CredentialBackend 读取凭据。
- API Key 回调每次请求读取当前凭据；空值、撤销、损坏或后端异常均阻止请求，不得回退到其他 Profile/Route。
- Base URL、协议和 model_id 属于目标身份快照；普通配置更新不改变现有 ResolvedModel。显式重新获取才应用新配置。
- 共享 Client 按事件循环隔离；Runtime 采用租约/引用管理，单个 Agent 退出不能关闭其他 Agent 正在使用的共享资源。
- 单请求取消只取消关联请求并关闭其响应流，不自动取消无关联的并发请求。
- ProviderRuntime 使用 `DefaultAsyncHttpx2Client(follow_redirects=False)`；Provider URL 返回 3xx 时不自动跟随，避免将带认证信息的请求转发到另一目标。
- 自定义 Header 必须校验、脱敏；其轮换策略需在 Provider Runtime 实现时补齐并测试。

## 验证证据

- PydanticAI 原生路径基准：CI #437 通过。
- HTTPX2/HTTPCore2 2.18.1 锁文件更新及完整依赖/安全/许可证检查：CI #440 通过。
- Bot Profile/ConfigRepository/加密凭据集成测试：CI #441 通过。测试验证同一 Model 的 API Key 轮换、撤销失败关闭、Base URL 更新不影响旧 Model、显式重新获取后使用新目标，以及凭据对象 repr/序列化不泄漏测试密钥。
- 首轮 ModelRoute/ModelRouter/ResolvedModel/ProviderRuntime 实现：CI #468 通过。测试覆盖 Profile 只读一次、ResolvedModel 不可变目标快照、共享 Client 租约计数、最后租约关闭、活动租约阻止 Runtime 关闭、跨事件循环拒绝，以及 Bot ConfigRepository 驱动的真实 Mock 请求。
- 应用层 AgentRuntime/AgentSession：CI #478 通过。测试覆盖同一会话固定 Route、工具调用/续答、普通请求和流式复用同一目标、Profile 更新只影响新会话、流未结束时阻止 Session 关闭、取消一个流不影响共享 Client 上的兄弟会话，以及活动 Session 阻止 Runtime 关闭。
- OpenAI SDK 3.65.0 的异步 API-key provider API：<https://github.com/openai/openai-python/blob/v3.65.0/src/openai/_client.py> 与 <https://github.com/openai/openai-python/blob/v3.65.0/src/openai/lib/_client_auth.py>。
- PydanticAI 锁定版本：`pydantic-ai-slim[mcp,openai]==2.79.0`；OpenAI SDK 锁定版本：`openai==3.65.0`。

## 尚未完成的生产验收门槛

本 ADR 不表示 PRD-02.3-A 已完成。以下工作仍未实现或验证：

1. ModelRouter/ResolvedModel/ProviderRuntime 与应用层 AgentRuntime/AgentSession 已有首轮实现；仍需接入正式 CLI/Worker/服务启动入口，并补齐持久化 Route、Gateway 目标类型与完整应用装配。
2. AgentRuntime 已有同一会话的工具调用/续答、普通请求和流式固定目标测试；仍需补齐真实业务工具集、结构化输出、多轮历史持久化和生产配置下的端到端回归。
3. 基础共享 Client 租约、最后租约关闭、活动租约保护、取消一个流不影响兄弟会话已有测试；高并发压力、关闭异常恢复和取消期间故障注入仍需专项验证。
4. 单个 Runtime 绑定事件循环并拒绝跨循环使用已有测试；生产应用按事件循环创建/关闭 Runtime 的装配仍需验证。
5. API Key 轮换/撤销已有测试；自定义 Header 采用目标快照，修改后需显式重新解析；日志、异常和运行时诊断的端到端脱敏仍需补齐。
6. 真实 Runtime 入口接入和两个独立 Mock 目标的完整回归。

这些门槛通过前，不启动 PRD-02.3-B，不将本 ADR 或 Spike 描述为生产模型调用功能已交付，也不将未验收内容同步到 `main`。

## 结果

- **正面：** 复用 PydanticAI 已有 OpenAI-compatible 模型执行能力，避免重复建设协议解析；Bot 仍控制 Profile、路由、凭据、安全和资源生命周期。
- **代价：** Bot 必须实现稳定的 Model/Provider Factory 与 Provider Runtime 生命周期边界，并跟踪 PydanticAI/OpenAI SDK 的版本兼容。
- **禁止事项：** 不允许 Agent 直接创建第二个 SDK Client；不允许每轮重新路由；不允许取消一个请求时无条件取消无关联并发请求。
