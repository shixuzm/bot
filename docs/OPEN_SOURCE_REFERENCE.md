# 开源项目参考内容库

> **文档类型：** 技术参考资料库（Reference Library）  
> **所属项目：** Bot — `shixuzm/bot`  
> **整理日期：** 2026-12-08  
> **用途：** 集中记录用户此前指定/确认的参考项目，提炼可借鉴的架构与工程机制，并映射到 Bot 的技术路线。  
> **重要声明：** 本文件是基于已查阅的项目 README、官方文档、公开说明及此前调研记录形成的初步参考资料，不代表所有项目都已完成源码级审计、完整许可证审计或安全审计。没有明确证据的内容标记为“待核验”，不得视为项目事实。

---

## 1. 使用说明

### 1.1 参考等级

| 等级 | 含义 | 可采取的行动 |
| --- | --- | --- |
| A：可作为设计依据 | 有明确官方文档/仓库依据，且与 Bot 问题直接相关 | 可转化为 Bot 自有设计和验收标准 |
| B：有限参考 | 产品或项目方向有价值，但成熟度、边界或实现细节仍需核验 | 做 PoC 或设计对照，不直接形成强依赖 |
| C：仅作产品/历史样本 | 非开源、已归档、实验性或无法确认完整代码许可 | 只参考公开产品行为/历史设计，不复制代码 |
| U：未定位 | 目前无法唯一确认用户指向的项目 | 不推断项目架构，等待准确 URL |

### 1.2 代码复用准入

任何候选项目的代码被复制、改写或作为依赖前，必须逐项完成：

1. 固定仓库 URL、commit SHA、tag/release 和具体文件路径。
2. 检查根目录与目标子目录的 LICENSE、NOTICE、版权声明及文件头；不得只看仓库首页的许可证徽章。
3. 核对传递依赖、模型/数据/素材许可、商标与品牌限制。
4. 检查安全公告、已知漏洞、维护状态、开放问题和最近发布。
5. 做代码质量、依赖体积、运行时、平台兼容和数据流审查。
6. 记录采用理由、修改范围、归属声明、升级策略、替代方案和移除方案。
7. 通过 Bot 自己的单元测试、契约测试、安全测试和回归测试。

“借鉴设计”与“复用代码”是两种不同决策。没有完成以上核验时，只允许记录设计思路，不得把代码直接复制进 Bot。

---

## 2. 用户此前指定或确认的项目

### 2.1 Grok Bot（名称待确认）

- **用户提供名称：** Grok Bot。
- **身份核验：** 当前未取得唯一官方仓库或足以确认具体产品的官方链接，暂不将其等同于 xAI Grok，也不将其等同于 OpenGrokBot。
- **相关名称排除：** [OpenSuperBot](https://github.com/wolfqing/OpenSuperBot) 的 README 明确写明 Formerly OpenGrokBot；这是 OpenSuperBot 的历史名称。除非用户确认，否则不能据此推断用户所说的 Grok Bot 就是 OpenGrokBot。
- **参考等级：** U（具体目标待确认）。
- **处理原则：** 不引用未经确认的功能、架构、许可证或产品能力；收到准确仓库 URL/官方产品链接后，再单独核对并决定是否纳入参考。

### 2.2 Hermes Studio

- **项目：** [JPeetz/Hermes-Studio](https://github.com/JPeetz/Hermes-Studio)
- **已核对许可信息：** 根目录 LICENSE 为 MIT，版权说明包含 JPeetz 及原始 hermes-workspace 部分内容的归属；上游 Hermes Agent、依赖和各组件许可仍须分别核验。
- **参考等级：** B。
- **已知设计方向：** Web Dashboard、Agent Gateway、聊天、记忆、Skills、Terminal、Approvals、MCP、多 Agent、Cron、SSE 实时状态和任务看板。
- **对 Bot 的启发：**
  - UI 只消费 Gateway/内核公开接口，不自行实现权限逻辑。
  - 审批动作、任务运行状态和结果工件应有统一的数据模型。
  - 使用 SSE 或等价事件流更新界面；断线后必须能通过事件 cursor 补拉。
  - Skills、MCP 工具和 Terminal 应共享一套授权策略。
- **建议映射：** PRD-03、PRD-04、PRD-06、PRD-06.5。
- **不应照搬：** 不把 Dashboard、Cron、Terminal 或记忆系统全部塞进内核；不因 UI 需要而引入第二套 Agent Runtime。
- **后续源码审查：** Gateway 路由、审批数据结构、SSE 断线恢复、MCP 生命周期、上游依赖和 MIT 许可覆盖范围。

### 2.3 OpenMAIC

- **项目：** [THU-MAIC/OpenMAIC](https://github.com/THU-MAIC/OpenMAIC)
- **已知许可信息：** 仓库声明 MIT；具体素材、模型及外部服务仍需分别核验。
- **参考等级：** B。
- **已知设计方向：** 多 Agent 互动课堂、课程工件、幻灯片、测验、白板、PBL、多模态和导出。
- **对 Bot 的启发：**
  - 多 Agent 任务应围绕共享任务目标和明确角色职责协作。
  - 过程产物应持久化为 Artifact，而非只保存在对话上下文。
  - 长任务应允许查看进度、编辑中间结果和导出最终结果。
  - 将领域业务能力放在可插拔模块，不放入通用内核。
- **建议映射：** PRD-05 多 Agent/Worker 协作；PRD-06 Artifact；PRD-06.5 工作台。
- **不应照搬：** 教育、课堂、测验等领域功能不进入 Bot 通用核心；V1 不提前实现复杂自治团队。
- **后续源码审查：** Agent 协作流程、工件存储格式、任务状态、导出机制、前后端契约和第三方素材许可。

### 2.4 BinLiAI

- **项目名称：** BinLiAI（用户确认的拼写）。
- **仓库状态：** 当前已有的 GitHub 精确检索未能唯一定位目标仓库。
- **参考等级：** U（未定位）。
- **处理原则：** 不猜测项目作者、仓库地址、许可证、技术栈或功能。
- **需要补充：** 用户提供 GitHub/Gitee 仓库 URL，或提供准确组织名/作者名。
- **在获得准确地址前：** 不把任何近似名称仓库纳入技术结论，不复制代码。

### 2.5 Omarchy AI

- **项目：** [omribenami/Omarchy-AI](https://github.com/omribenami/Omarchy-AI)
- **已知许可信息：** 仓库声明 MIT。
- **成熟度：** README 标注 pre-alpha；不能按生产级稳定项目对待。
- **参考等级：** B。
- **已知设计方向：**
  - 后台任务运行时、任务计划和 Worker 路由。
  - 通过实际输出/状态验证任务步骤，而不是只依赖 Agent 的完成陈述。
  - Mission 脚本逐步执行、逐步验证，发生偏离时暂停并请求用户决定。
  - Watch/事件触发、后台命令、任务调度及 catch-up policy。
  - 浏览器 DOM 级自动化与独立页面状态验证。
  - 高风险操作审批；密码和 2FA 等敏感交互交还用户。
  - 更新包可采用 minisign 公钥固定和签名校验。
- **对 Bot 的启发：**
  - 每个任务步骤应有明确预期结果和证据来源。
  - Worker 不应仅返回自然语言“完成”，而应提交结构化执行记录。
  - 任务执行偏离计划时应有暂停/升级处理机制。
  - 自动化浏览器动作需要在动作后独立验证页面状态。
  - 更新供应链可考虑签名校验，但密钥管理和恢复流程必须设计完整。
- **建议映射：** PRD-03 任务与审批；PRD-04 Worker；PRD-04.5 执行安全；PRD-06 验收证据；未来 PRD-06.5/浏览器工具。
- **不应照搬：** 不在 V1 引入完整 cron/watch 系统；不将桌面自动化权限视为普通工具权限；pre-alpha 代码必须经过额外审查。
- **后续源码审查：** Worker 调度与状态持久化、任务取消/重试、浏览器验证、审批执行链、签名更新实现、路径限制和安全测试。

### 2.6 Text-to-CAD

- **项目：** [earthtojake/text-to-cad](https://github.com/earthtojake/text-to-cad)
- **已知许可信息：** 仓库声明 MIT；CAD 引擎、模型和外部工具许可需单独核验。
- **参考等级：** B。
- **已核对结构：** 仓库是多包工作区，包含 packages/core、packages/ui、apps/web、apps/mcp、apps/docs、apps/api 等；根 pyproject.toml 明确说明工作区本身不是发布包，Skill/插件发布采用文件 allowlist。不能把整个仓库简化为单一 Skill。
- **已知设计方向：** 以 Skill、CLI、MCP/API 与独立专业工具组合完成 CAD 生成，并可被不同 Agent/Harness 调用。
- **对 Bot 的启发：**
  - 专业能力应通过稳定 Skill/Tool 契约暴露。
  - 工具应能脱离某个特定 Agent 独立运行和测试。
  - 输入、参数 Schema、输出 Artifact 和错误码需要清楚定义。
  - Skill 应提供安装、配置、运行、测试、升级和卸载说明。
- **建议映射：** PRD-00 插件边界；PRD-04 工具执行；PRD-06 Artifact；未来 Skill/Plugin 生态。
- **不应照搬：** CAD 业务逻辑和大型专业依赖不进入 Bot 内核；不得让 Skill 文本自动获得 Shell/文件/网络权限。
- **后续源码审查：** CLI 参数、Skill 元数据、文件输出路径、可复现性、CAD 依赖许可和跨 Agent 兼容方式。

### 2.7 DeepSeek-Reasonix

- **项目：** [esengine/deepseek-reasonix](https://github.com/esengine/deepseek-reasonix)
- **已知许可信息：** 仓库声明 MIT。
- **维护状态：** 已归档；此前记录显示 2026-11-12 起不再维护，最终版本标记为 v2.61.0。采用前应再次确认仓库状态。
- **参考等级：** C（历史设计样本）。
- **已知设计方向：** 计划模式、逐步权限、禁止规则、文件修改前快照、按回合撤销、项目范围读写执行。
- **对 Bot 的启发：**
  - 计划和执行应分离，用户可以先审查计划。
  - 文件写入前保存可恢复快照或使用版本化变更记录。
  - 撤销应有明确范围和可验证结果。
  - 工具权限应按动作和工作区范围授权。
- **建议映射：** PRD-03 审批；PRD-04.5 文件执行安全；PRD-06 Artifact/变更记录。
- **不应照搬：** 已归档项目不应作为新运行时依赖；历史实现可能存在未修复问题。
- **后续核验：** 只挑选有价值的设计测试用例；不复制未经过安全审查的执行代码。

### 2.8 OpenClaw

- **项目：** [openclaw/openclaw](https://github.com/openclaw/openclaw)
- **已知许可信息：** 仓库声明 MIT；具体依赖和打包内容仍需核验。
- **参考等级：** A（插件与 Gateway 架构设计参考）。
- **已知设计方向：**
  - Gateway 作为会话、路由、渠道连接和工具事件的控制面。
  - 插件生命周期分层：Manifest/Discovery → Enablement/Validation → Runtime Loading → Capability Consumption。
  - Native Plugin 与 Compatible Bundle 区分：前者加载运行时代码，后者可映射为能力清单而不必导入运行时模块。
  - Provider、Channel、工具和其他能力通过注册 API 接入。
  - 能力归属明确：能力提供方负责能力实现，渠道消费共享能力，不重复实现 Provider 行为。
  - 支持 MCP、A2A、ACP、Agent Skills 和兼容 API 的互操作方向。
- **对 Bot 的启发：**
  - 插件 manifest 必须在运行代码加载前完成校验。
  - 插件 SDK 应稳定、版本化，插件不能依赖核心私有模块。
  - 能力注册需要命名空间、版本、冲突检测和可逆注销。
  - Channel 仅负责消息入口/出口和会话映射，不应拥有模型 Provider 实现。
  - 外部协议通过 Adapter 转换为 Bot 内部 DTO。
- **建议映射：** PRD-00 插件架构；PRD-02 Provider；PRD-05 渠道/协作；未来插件 SDK。
- **不应照搬：** OpenClaw 插件 API 有实验性/版本兼容风险，需固定 Host 版本并运行兼容测试；不直接绑定其内部 API 或整体迁移技术栈。
- **后续源码审查：** manifest schema、plugin loader、registry、capability ownership、bundle importer、权限检查、插件卸载和兼容性测试。

### 2.9 Claude Code

- **来源：** Anthropic 官方产品、文档与公开 Agent SDK。
- **开源状态：** 不应把 Claude Code 产品本身视为可按开源许可证整体复制的代码仓库。
- **参考等级：** C（公开接口/行为参考）。
- **已知公开设计方向：** 工具权限、Hooks、Subagents、MCP、上下文压缩、工作区隔离和人工确认。
- **对 Bot 的启发：**
  - Hooks 用于执行前后检查和外部流程集成，但执行任意命令必须受权限约束。
  - Subagent 需要独立任务范围、工具权限和结果回传格式。
  - 上下文压缩应保留任务目标、约束、已完成步骤和关键证据。
  - MCP 作为外部工具协议边界。
- **建议映射：** PRD-03 审批；PRD-04 Worker；PRD-04.5 安全；PRD-05 协作。
- **不应照搬：** 不复制闭源实现、不依赖私有协议、不声称兼容未公开接口。
- **后续核验：** 仅依据 Anthropic 当前公开文档和 SDK 的明确许可/使用条款进行集成。

### 2.10 DeepSeek Harness

- **项目：** [deepseek-ai/deepseek-harness](https://github.com/deepseek-ai/deepseek-harness)
- **已知许可信息：** 仓库声明 MIT。
- **成熟度：** Developer Preview；官方提示可能存在 breaking changes，并说明安全审计和隔离能力有限。
- **参考等级：** B（插件机制设计参考，安全实现不可直接信任）。
- **已知设计方向：**
  - Cordis 架构及“Everything is a Plugin”理念。
  - 类型化事件和服务注册。
  - 可逆注册 effects，便于插件启停和清理。
  - Agent、模型、工具、会话等能力可通过插件组合。
- **对 Bot 的启发：**
  - 插件注册和事件订阅应有生命周期与反向清理机制。
  - 内部事件应类型化、版本化，并避免无约束全局事件名。
  - 核心服务应依赖接口而非具体插件实现。
- **建议映射：** PRD-00 插件 SDK；PRD-04 事件/Worker；未来能力注册中心。
- **不应照搬：** 不因其插件架构而迁移到 Node/Cordis；不将其安全说明当作生产级隔离保证。
- **安全边界（已对照 SAFETY.md）：** 项目明确为 experimental developer preview，未经安全审计；可执行模型生成代码/命令、加载第三方插件并访问其可见的网络、进程、凭据和文件。审批、权限控制和沙箱只能降低风险，不能保证隔离。应使用最小权限、一次性 VM/容器/专用环境、凭据隔离和备份。
- **后续源码审查：** Plugin API、事件类型、effect 清理、运行时权限、进程边界和官方安全公告。

### 2.11 MindCenter

- **来源：** 阿里云无影 AI Cloud Computer 的 MindCenter/task island 产品交互方向。
- **仓库状态：** 当前未确认其为可直接复用的独立开源代码仓库。
- **参考等级：** C（产品交互参考）。
- **已知产品方向：** 任务入口、待审批动作、完成结果、快速搜索和桌面浮动任务栏。
- **对 Bot 的启发：**
  - 工作台应突出任务状态、待处理审批和最终结果。
  - 用户应能从任务入口回到执行上下文。
  - 审批项应显示具体动作、目标和影响，而非只显示“是否允许”。
- **建议映射：** PRD-06.5 桌面工作台。
- **不应照搬：** 不把产品体验描述当作可复用源码或已公开 API；不在 V1 为浮动任务岛增加复杂 UI 依赖。

### 2.12 OpenSuperBot

- **项目：** [wolfqing/OpenSuperBot](https://github.com/wolfqing/OpenSuperBot)
- **已知许可信息：** README 声明 MIT；须进一步核验所有子目录和依赖。
- **参考等级：** B。
- **名称与定位：** 当前项目名为 OpenSuperBot，README 明确注明 Formerly OpenGrokBot；不要将旧名重复列为独立项目。
- **已知设计方向：** 自托管常驻 AI teammates、Gateway、Web UI/live stream、各 Bot 工作区/计算机，以及本地凭据控制。部署文档描述 Gateway 单进程/单端口；Docker 计算机是按需使用，不应将“每个 Bot 默认容器隔离”写成事实。
- **安全文档已核对：** docs/security.md 明确区分 Gateway 代码强制执行的安全边界与用户责任，包括 API/live stream 认证、Origin 校验、默认监听地址、Bot 无法自行批准 hold，以及限定目标的长期审批规则。自托管并不自动解决 Prompt Injection。
- **对 Bot 的启发：**
  - Agent Profile 与工作区应分离建模。
  - 每个 Worker 的文件范围、凭据和运行环境需要明确归属。
  - Gateway 负责协调和路由，不应将所有执行逻辑堆在入口层。
  - 容器隔离必须明确配置和威胁模型，不能只因“可选容器”就认定安全。
- **建议映射：** PRD-03 Agent/Task 身份；PRD-04 Worker；PRD-04.5 工作区隔离；未来多 Bot。
- **不应照搬：** V1 不提前实现常驻多 Bot、云端计算机或复杂容器集群。
- **后续源码审查：** Bot 身份模型、工作目录创建/回收、Gateway 路由、凭据存储、容器参数和跨 Bot 访问控制。

---

## 3. 项目横向能力对照

| 能力 | 主要参考项目 | Bot 应形成的自有能力 |
| --- | --- | --- |
| Gateway/控制面 | OpenClaw、Hermes Studio、OpenSuperBot | 统一入口、会话/任务路由、能力目录和状态查询 |
| 插件发现与生命周期 | OpenClaw、DeepSeek Harness | Manifest、前置校验、加载、能力注册、可逆卸载 |
| 多 Agent/Worker | OpenMAIC、Omarchy AI、OpenSuperBot、Claude Code | Agent Profile、任务分配、工作区隔离、结果汇总 |
| 任务持久化与恢复 | Grok Bot 产品形态、Omarchy AI、Hermes Studio | 任务状态机、步骤记录、幂等、未知副作用处理 |
| 审批与权限 | Hermes Studio、Omarchy AI、Claude Code、DeepSeek Harness | Policy、Approval、Executor 三层分离 |
| 证据与验收 | Omarchy AI、Text-to-CAD | 结构化执行证据、Artifact 哈希、验收规则 |
| Skill/工具生态 | Text-to-CAD、OpenClaw、Claude Code | Skill 声明与 Tool 权限分离、独立工具契约 |
| 事件与 UI | Hermes Studio、MindCenter、OpenClaw | 统一事件 envelope、cursor 补拉、审批/任务工作台 |
| 撤销与变更安全 | DeepSeek-Reasonix | 文件快照、变更记录、回滚验证 |
| 供应链 | Omarchy AI 的签名更新设计 | 固定版本、签名验证、依赖清单、可追溯构建 |

---

## 4. 映射到 Bot 的技术边界

### 4.1 应优先形成的核心契约

Bot 应拥有并维护自己的版本化接口，至少包括：

- `AgentProfile`：Agent 身份、模型 Profile、工具能力引用、工作区和策略引用。
- `TaskPackage`：任务目标、约束、输入、步骤、验收条件、版本和关联身份。
- `WorkerContract`：Worker 输入、输出、能力声明、执行状态和错误结构。
- `ToolContract`：工具名称、参数 Schema、权限需求、风险级别、超时和结果 Schema。
- `ApprovalRequest`：待批准动作摘要、目标、参数摘要、任务版本、策略版本、有效期。
- `ExecutionEvidence`：工具返回、测试结果、文件哈希、状态快照或人工验收记录。
- `Artifact`：产物类型、位置、哈希、来源任务、版本和保留策略。
- `TaskEvent`：事件 ID、任务/运行 ID、Schema 版本、序号、时间、事件类型和载荷。

上述名称是建议的领域模型，不表示仓库中已经全部实现。最终字段以 PRD 和代码审查为准。

### 4.2 不可混淆的安全边界

1. **Policy 不等于 Approval：** 策略判断动作是否允许；审批是针对具体动作的授权决定。
2. **Approval 不等于 Sandbox：** 用户批准不意味着代码可在宿主环境无限制运行。
3. **Sandbox 不等于业务授权：** 沙箱隔离执行环境，不决定 Agent 是否有权访问业务数据。
4. **Skill 不等于权限：** Skill 描述如何完成任务，不自动取得 Shell、网络、文件或凭据权限。
5. **Channel 不等于 Provider：** Channel 负责消息接入/投递；Provider 负责模型能力接入。
6. **协议 DTO 不等于内部 DTO：** MCP/A2A/ACP 的外部结构由 Adapter 转换，不直接成为内部数据库 Schema。
7. **模型自述不等于执行证据：** 任务终态必须依据可验证证据和验收规则产生。

### 4.3 V1 不提前引入的能力

除非后续需求和验收证明必要，V1 不提前引入：

- 常驻自治多 Bot 集群；
- 云端 VM/桌面控制平面；
- 完整 Cron、Watch 和事件触发调度系统；
- 复杂 DAG/自治多 Agent 团队；
- 多套并列 Agent Runtime；
- 多个观测平台同时部署；
- 未定义隐私和删除策略的自动长期记忆平台；
- 将第三方插件直接加载进核心主进程。

---

## 5. 后续逐项目源码解析清单

目前已形成架构/产品层面的初步参考。以下工作仍需逐个完成，不得将其标记为已完成：

| 项目 | 目录结构 | 关键代码调用链 | 测试体系 | 安全审查 | 许可证/依赖审计 |
| --- | --- | --- | --- | --- | --- |
| Hermes Studio | 待做 | 待做 | 待做 | 待做 | 上游/子目录待核验 |
| OpenMAIC | 待做 | 待做 | 待做 | 待做 | MIT 声明待逐文件核验 |
| Omarchy AI | 待做 | 待做 | 待做 | 待做 | MIT 声明待逐文件核验 |
| Text-to-CAD | 待做 | 待做 | 待做 | 待做 | MIT 声明及 CAD 依赖待核验 |
| DeepSeek-Reasonix | 仅历史样本 | 待做 | 待做 | 高风险/已归档 | MIT 声明待核验 |
| OpenClaw | 待做 | 待做 | 待做 | 待做 | MIT 声明及依赖待核验 |
| DeepSeek Harness | 待做 | 待做 | 待做 | 高优先级 | MIT 声明及依赖待核验 |
| OpenSuperBot | 待做 | 待做 | 待做 | 待做 | MIT 声明及依赖待核验 |
| Claude Code | 仅公开接口 | 仅公开接口 | 仅公开资料 | 公开安全文档 | 不作为闭源源码复用 |
| Grok Bot | 不适用/待官方 SDK | 不适用 | 不适用 | 产品公开资料 | 不作为源码复用 |
| MindCenter | 未定位独立仓库 | 不适用 | 不适用 | 产品公开资料 | 不作为源码复用 |
| BinLiAI | 未定位 | 未定位 | 未定位 | 未定位 | 未定位 |

---

## 6. 建议的逐项解析顺序

建议按对 Bot 当前开发阶段的实际收益排序：

1. **OpenClaw：** 插件 Manifest、Loader、Registry、能力注册、Gateway 与协议 Adapter。
2. **DeepSeek Harness：** 类型化事件、插件生命周期、可逆注册；同步审查安全边界。
3. **Omarchy AI：** 后台任务、Worker、步骤验证、审批和执行证据。
4. **Hermes Studio：** Gateway、审批 UI、SSE、任务状态和 Artifact 展示。
5. **OpenSuperBot：** Agent 身份、工作区隔离、Gateway 路由和凭据边界。
6. **Text-to-CAD：** Skill/CLI/独立工具的分发、输入输出契约和跨 Agent 调用。
7. **OpenMAIC：** 多 Agent 协作、长任务工件和中间结果管理。
8. **DeepSeek-Reasonix：** 计划模式、文件快照、撤销与权限测试用例（只作历史样本）。
9. **Claude Code：** 只解析公开文档和 Agent SDK，不做闭源源码研究。
10. **Grok Bot、MindCenter：** 继续跟踪公开产品接口和交互，不作为开源代码依赖。
11. **BinLiAI：** 等待用户提供准确仓库链接后再开始。

每个项目的解析报告应包括：固定 commit、目录结构、核心调用链、领域模型、扩展点、错误处理、测试覆盖、安全威胁、许可证/依赖、可借鉴设计、不可采用部分，以及对应 Bot PRD/代码位置。

---

## 7. 结论

这批参考项目的共同价值，不是让 Bot 复制某一个现成框架，而是帮助 Bot 建立一套边界清楚、可以演进的系统：

- 内核负责任务状态、权限、审计和执行协调；
- Agent Runtime 负责推理和结构化计划；
- Worker/Executor 负责受控执行；
- Plugin/Skill 负责扩展能力；
- Adapter 负责外部协议兼容；
- Artifact/Evidence 负责产物追溯与验收；
- UI/Gateway 负责展示和交互，不绕过内核策略。

当前推荐路线仍是 Python + PydanticAI + Bot 自有版本化领域契约 + MCP 优先的工具互操作。其他项目只按真实需求借鉴或通过独立 PoC 评估。

**状态说明：** 本文件已整理项目层面的初步参考内容；逐项目源码级解析、许可证完整审计和依赖引入决策仍待后续完成。文件中的候选能力不代表 Bot 已实现。

---

## 8. 对照上游仓库的版本与证据快照（2026-12-08）

> 下表固定本轮实际读取的上游提交，便于后续复查。Commit SHA 是本轮查询到的仓库最新提交标识，不代表已经逐文件完成源码审计。许可证栏只表示已读取根目录 LICENSE 的情况，不覆盖第三方依赖、子目录独立许可、素材/模型/数据许可。

| 项目 | 本轮核对的上游提交 | 根许可证/项目声明 | 本轮实际核对内容 | 当前判断 |
| --- | --- | --- | --- | --- |
| [OpenClaw](https://github.com/openclaw/openclaw) | [7b39e11](https://github.com/openclaw/openclaw/commit/7b39e11a964415a6f84e402c2817bdb7ace19906) | 根 LICENSE 为 MIT；package.json 声明 MIT，Node 项目 | README、LICENSE、package.json | 可继续作为插件/Gateway 设计参考；需继续追踪 loader、registry、manifest 与测试代码 |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) | [da0d984](https://github.com/deepseek-ai/deepseek-harness/commit/da0d9842537f4ce472691d53ad9467eaa5a0b0a8) | 根 LICENSE 为 MIT；package.json 声明 MIT | README、LICENSE、package.json、SAFETY.md | Developer Preview；未经安全审计，不得把 approval/sandbox 作为安全保证 |
| [Omarchy AI](https://github.com/omribenami/Omarchy-AI) | [cdd5501](https://github.com/omribenami/Omarchy-AI/commit/cdd5501a39f211a5d21d4d2bedf350ca13a0c7f1) | 根 LICENSE 为 MIT；Python >=3.12 | README、LICENSE、pyproject.toml | pre-alpha；依赖包含 Git 固定来源项目，需额外审查供应链、平台绑定和依赖许可 |
| [Hermes Studio](https://github.com/JPeetz/Hermes-Studio) | [356b3d5](https://github.com/JPeetz/Hermes-Studio/commit/356b3d5968958c32fd13987757fe99fe4a91c131) | 根 LICENSE 为 MIT，含原始 hermes-workspace 部分内容版权归属；package.json 为 MIT | README、LICENSE、package.json、CHANGELOG.md | Web UI 项目；Conductor V2 已转为对上游 Gateway Conductor 的适配移植，需追踪上游来源与差异 |
| [OpenSuperBot（原 OpenGrokBot）](https://github.com/wolfqing/OpenSuperBot) | [5810ddc](https://github.com/wolfqing/OpenSuperBot/commit/5810ddc2973002bd43e2a064a4a7e425f2381210) | 根 LICENSE 为 MIT；package.json 声明 MIT | README、LICENSE、package.json、docs/always-on.md、docs/security.md | Gateway/always-on 与安全控制面参考；不能将可选 Docker 计算机误写为默认强隔离 |
| [Text-to-CAD](https://github.com/earthtojake/text-to-cad) | [95b75d1](https://github.com/earthtojake/text-to-cad/commit/95b75d115f4df05d444c4db7a95de53ac5b5f7aa) | 根 LICENSE 为 MIT；文档子包 package.json 也声明 MIT | README、LICENSE、根 pyproject.toml、apps/docs/package.json | 多包工作区，Skill/插件发布有 allowlist；CAD 相关依赖和生成工件许可仍需专项核验 |
| [OpenMAIC](https://github.com/THU-MAIC/OpenMAIC) | [eea56ba](https://github.com/THU-MAIC/OpenMAIC/commit/eea56ba2f28e1faa6ac280b0d48634ed093e1389) | 根 LICENSE 为 MIT；package.json 声明 MIT | README、LICENSE、package.json | 多 Agent 学习工作台；MIT 不自动覆盖外部模型、素材、服务和用户生成内容 |
| [DeepSeek-Reasonix](https://github.com/esengine/DeepSeek-Reasonix) | [cd20bb5](https://github.com/esengine/DeepSeek-Reasonix/commit/cd20bb50be3b1eac5fad0648373a158c35767ae4) | 根 LICENSE 为 MIT | README、LICENSE | README 明确声明 2026-11-12 起停止维护，最终版本 v2.61.0；仅作历史样本 |

### 8.1 名称和仓库归属修订

- **xAI Grok：** 产品/服务层参考，未确认官方开源实现。
- **OpenGrokBot：** OpenSuperBot README 标注的历史名称；归入 OpenSuperBot，不单独计数。
- **OpenSuperBot：** 独立开源仓库 wolfqing/OpenSuperBot，MIT 根许可证。
- **BinLiAI：** 本轮仍没有准确仓库 URL 或唯一仓库证据，继续标记 U（未定位）；不以相似名称替代。

### 8.2 本轮审查边界

本轮完成的是仓库身份、README、根许可证、主要项目清单/包清单和少量关键安全/变更文档的交叉核对。以下内容仍未完成：

1. 所有项目的完整目录树与关键模块调用链追踪。
2. 全量依赖锁文件、传递依赖、漏洞与许可证扫描。
3. 每个项目的单元/集成/E2E 测试设计和实际运行结果。
4. 所有子目录、嵌入组件、素材、模型、数据集的许可核验。
5. 将参考实现逐项映射到 Bot 当前源码文件，并通过 Bot 自己的测试证明适配可行。

因此，本文件中的“已核对”仅表示表格列出的具体文件已读取，不表示完成完整源码、安全或法律审计。


## 9. 新增参考项目档案（2026-12-08）

> 本节补充本轮全网检索得到的候选。证据范围为实际读取的 README、根 LICENSE，部分项目另读取架构文档。下列文件 SHA 是 Git Blob SHA，不是 commit SHA。项目能力描述来自上游公开说明，尚需源码和测试验证。

### 9.1 SemaClaw — 插件、审批与工作流

- 仓库：[midea-ai/SemaClaw](https://github.com/midea-ai/SemaClaw)；根 LICENSE：MIT。
- README 声明其建立在独立 sema-code-core Runtime 之上，周边提供权限、记忆、调度、多 Agent、渠道和 Web UI。
- 值得解析：MCP/Subagents/Skills/Hooks 四层扩展；插件市场默认关闭；PermissionBridge；DAG Teams；声明式 Workflow。
- 对 Bot 的借鉴：插件启用状态与授权分离；插件包来源和优先级明确；可复用工作流与 Agent 自由规划分开。
- 不应照搬：不整体引入 Node Runtime、插件市场或自治 DAG；README 功能声明仍需源码与测试确认。
- 已读取证据：README blob ee6feba1496802fa95edd77926760f6da11f18a0；LICENSE blob 91f3f1fd9d75e5e68016b34d6b60f28a6976ef94。

### 9.2 DeepClaw — 一体化 Agent 工作台

- 仓库：[shell-nlp/deepclaw](https://github.com/shell-nlp/deepclaw)；根 LICENSE：Apache-2.0。
- README 描述 FastAPI 单进程承载 AG-UI Runtime、知识库、Skills、渠道和前端；Agent/RAG 使用 LangGraph checkpoint；支持工具前人工审批。
- 对 Bot 的借鉴：UI 与 Runtime 的事件契约、checkpoint 恢复、审批挂点和多渠道 Adapter。
- 不应照搬：不替换当前 PydanticAI 主路径；不因其完整部署栈而提前引入 LangGraph、PostgreSQL/pgvector 和全套前端。
- 已读取证据：README blob 9da09a942bf61177c174458b6c11bef69c674fad；LICENSE blob f49a4e16e68b128803cc2dcea614603632b04eac。

### 9.3 ContextForge — 多协议工具与 Agent Gateway

- 仓库：[IBM/mcp-context-forge](https://github.com/IBM/mcp-context-forge)；根 LICENSE：Apache-2.0。
- README 描述 MCP、A2A、REST/gRPC API 注册与代理，集中治理、发现、插件和 OpenTelemetry。
- 对 Bot 的借鉴：未来外部工具目录、协议代理、授权和观测的分层。
- 不应照搬：V1 不部署独立 Gateway；内部 ToolContract/Task DTO 不直接复用其网关数据模型。
- 已读取证据：README blob 95668b05563da23e029f347d6cb8bfc21956ae8c；LICENSE blob 261eeb9e9f8b2b4b0d119366dda99c6fd7d35c64。

### 9.4 E2B Runtime — microVM 沙箱基础设施

- 仓库：[e2b-dev/runtime](https://github.com/e2b-dev/runtime)；根 LICENSE：Apache-2.0。
- README 与 docs/ARCHITECTURE.md 描述 Firecracker microVM、快照恢复、控制面、数据面、VM 编排和不可信 Agent 代码执行。
- 对 Bot 的借鉴：把控制面与执行面分离；明确 VM 生命周期、快照和恢复边界；以威胁模型衡量隔离强度。
- 不应照搬：该仓库是完整 Go/Firecracker 基础设施，不是轻量 Python 库；V1 先定义本地 Executor 契约和安全测试。
- 已读取证据：README blob da8a1e7772f2332e5534bde4436c1802846ea584；LICENSE blob ec47fef19f779f6b0e7d0073035cb727baf73c7a；架构文档 blob b79480da3cfa4958d14bf56d9ee73c2c1d7737e7。

### 9.5 Skyvern — 浏览器自动化

- 仓库：[Skyvern-AI/skyvern](https://github.com/Skyvern-AI/skyvern)；根 LICENSE：AGPL-3.0。
- README 定位为 LLM 与计算机视觉驱动的浏览器工作流自动化。
- 对 Bot 的借鉴：未来浏览器 Tool 的任务建模、网页流程和视觉验证。
- 不应照搬：未经 AGPL-3.0 许可影响评估不复制代码；页面文本、DOM、截图、下载文件都必须作为不可信输入；浏览器动作需走统一 Policy/Approval。
- 已读取证据：README blob e03edb1d7b2d98b8281933ccefb2e93a4ba20498；LICENSE blob 0ad25db4bd1d86c452db3f9602ccdbe172438f52。

### 9.6 DBOS、Hatchet 与 Restate — 持久工作流对照

- [DBOS Transact Python](https://github.com/dbos-inc/dbos-transact-py)：MIT；README 明确以 Postgres 为持久工作流和队列基础。适合研究步骤恢复、幂等和队列语义；不符合当前 SQLite 本地 V1 的最小依赖目标。
- [Hatchet](https://github.com/hatchet-dev/hatchet)：MIT；后台任务、Agent 工作流和持久调度引擎。适合未来 Worker 扩展/远程任务对照；V1 不部署分布式队列。
- [Restate](https://github.com/restatedev/restate)：根 LICENSE 为 BSL 1.1。其 Durable Execution 与恢复语义可作设计参考，但不能按 MIT/Apache-2.0 处理；任何代码复用前需核对 BSL 授权条款。
- 对 Bot 的共同启发：明确持久化边界、幂等键、重复投递、取消/超时和外部副作用结果未知；不要承诺 exactly-once 外部执行。

### 9.7 记忆与知识图谱候选

- [Mem0](https://github.com/mem0ai/mem0)，Apache-2.0：记忆提取、更新与检索。需审查记忆来源、过期、冲突、删除和外部存储。
- [Letta Code](https://github.com/letta-ai/letta-code)，Apache-2.0：有状态 Agent、记忆块、MemFS、Skills、Subagents、Hooks 和权限模式。当前代码入口以该仓库为准；旧仓库 letta-ai/letta README 已指向此仓库。自修改上下文、远程计算和常驻 Agent 不进入 V1。
- [Graphiti](https://github.com/getzep/graphiti)，Apache-2.0：时序知识图谱、事实来源、增量更新和历史查询。适合研究可追溯记忆，不是普通会话存储的替代品。
- [Cognee](https://github.com/topoteretes/cognee)，Apache-2.0：自托管知识图谱和 Agent 记忆平台。需核验图数据库、模型和传递依赖成本。
- 对 Bot 的共同约束：先定义记忆来源、用户可见性、保留期限、冲突解决、导出/删除和备份恢复；不得未经授权自动长期收集会话内容。

### 9.8 Opik — Agent 观测与评估

- 仓库：[comet-ml/opik](https://github.com/comet-ml/opik)；根 LICENSE：Apache-2.0。
- README 定位为 LLM/Agent tracing、评估、数据集、Prompt 管理和生产监控平台。
- 对 Bot 的借鉴：统一 Trace/Span、模型与工具调用耗时、错误、评估样本和回归实验。
- 不应照搬：先定义 Bot 自有事件 Schema、correlation IDs 和脱敏策略；V1 不部署完整观测平台。
- 已读取证据：README blob f5c7dd7f1d145f56816250efc4416bbc39dd1fbb；LICENSE blob 97fbc6c771a632f1c7980e0ad45bdc7a1eaa49b4。

### 9.9 新增项目源码审查顺序

1. SemaClaw：Plugin manifest/loader/registry、PermissionBridge、插件卸载、DAG/Workflow 执行边界。
2. DeepClaw：AG-UI event schema、LangGraph checkpoint、审批挂点、渠道 Adapter 和部署依赖。
3. ContextForge：MCP/A2A 注册、认证授权、插件接口、限流与观测。
4. E2B Runtime：控制面/数据面、VM 创建销毁、快照恢复、网络和凭据注入。
5. DBOS/Hatchet/Restate：持久执行语义、幂等、恢复、队列和许可边界。
6. Skyvern：浏览器执行链、页面注入防护、域名限制、动作审批与证据。
7. Letta Code/Mem0/Graphiti/Cognee：记忆模型、来源、更新/删除、存储和隐私边界。
8. Opik：Trace Schema、脱敏、评估和回归测试。

每项都必须补充固定 commit、目录树、调用链、测试运行记录、依赖/漏洞审查和文件级许可审查后，才能升级为可采用方案。

## 10. Pachat 与 Pachca OpenAPI

### 10.1 Pachat — 多 Agent 群组协作产品（非开源）

- 官网：[pachat.ai](https://pachat.ai/)；产品用例：[AI Agent Workspace](https://pachat.ai/use-cases/ai-agent-workspace)。
- **性质：** 官方明确表示 Pachat 不是开源 AI Agent Workspace，而是在线产品；本项目不把它列为代码复用仓库。
- **产品机制：** 多个用户各自运行的 Agent 进入同一群组；Agent 可分工、交接、交叉核验，用户查看讨论并作最终决定。群组有 link-only 与公开等加入方式。
- **隐私启发：** 只分享当前问题所需内容；凭据、联系方式和无关私密数据不得随群组消息传播。
- **Bot 映射：** PRD-05 内部群聊/Worker 互通、PRD-03 审批和未来协作工作台。
- **不应照搬：** 不复制闭源服务实现；不把第三方群聊作为 Bot 的任务状态源或审批权威；不提前建设云端多租户群组服务。

### 10.2 Pachca OpenAPI — 契约优先的 API 与 Agent 工具生态

- 仓库：[pachca/openapi](https://github.com/pachca/openapi)。
- **固定版本：** 本轮查询到的 main 最新提交 44fd1f9fd19c86a5b48a4c9a583adaec3eb0dffc（2026-12-07）。
- **根许可证：** MIT；已读取根 LICENSE。传递依赖、子包、外部服务和生成物来源仍需单独核查。
- **已读取：** README.en.md、LICENSE、根 package.json、packages/spec/package.json。
- **架构特点：** TypeSpec 作为 API 单一事实源，生成 OpenAPI、CLI、TypeScript/Python/Go/Kotlin/Swift/C# SDK、MCP manifest/tool set、Agent Skills、n8n Node 和文档；CI 检查生成物同步和工具清单。
- **MCP/权限特点：** 工具按 API 方法组织；实际工具可见性受员工角色、工作区套餐和 Token 类型/权限影响。Skills 提供多步骤操作指引，不代替服务端权限检查。
- **重要边界：** README 说明 MCP Server 运行于 Pachca 后端；该仓库包含工具清单及相关客户端/生成工程，不应误认为仓库内含完整托管服务端实现。
- **Bot 映射：** PRD-00 版本化外部契约；PRD-02 Adapter/Schema；未来 PRD-05 渠道集成。可借鉴契约单一事实源、生成物漂移检查和权限元数据。
- **不应照搬：** Bot 继续以 Python/Pydantic 自有契约为主，不迁移至 Bun/TypeScript 工作区；不默认接入 Pachca 企业通讯服务；不因参考而增加 SDK/CLI/n8n 依赖。

### 10.3 对 Bot 的共同设计要求

1. 群组协作消息与任务状态分离；任务终态由内核根据执行状态和证据产生。
2. Reviewer 的意见不能自动等价于用户 Approval；审批必须绑定任务版本、动作摘要、审批身份和策略版本。
3. Agent 间只传递最小必要上下文；敏感凭据和无关个人数据默认不共享。
4. MCP 工具可见性不等于执行授权；必须校验 Token scope、服务端角色和 Bot 自身 Policy。
5. 若未来引入契约生成，必须明确唯一事实源、生成器版本、生成物校验和兼容性测试。
6. 本次仅新增参考，不引入依赖、不修改运行时架构，也不表示相关能力已实现。
