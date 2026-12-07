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

### 2.1 Grok Bot（xAI 产品，非 OpenGrokBot）

- **项目/来源：** xAI 的 Grok 产品及其公开产品介绍。
- **仓库状态：** 本次未确认存在可直接复用的官方 Grok Bot 开源实现；不得将名称相似的第三方仓库视为 xAI 官方源码。
- **名称辨析：** [OpenSuperBot](https://github.com/wolfqing/OpenSuperBot) 的当前 README 明确写明其 Formerly OpenGrokBot；这里的 OpenGrokBot 是 OpenSuperBot 的历史项目名称，不等于 xAI Grok，也不应重复统计为另一个独立参考仓库。
- **参考等级：** C（产品形态参考）。
- **本轮证据边界：** 尚未取得足以确认用户所指具体 Grok Bot 产品/仓库的唯一官方来源；因此不再把常驻 AI teammate、独立计算机、Gateway 或审批等 OpenSuperBot 的功能归到 xAI Grok 名下。需要以用户给出的准确链接或官方产品资料为准。
- **对 Bot 的启发：**
  - 将“对话”与“可持续执行的任务”分离。
  - 任务需要有状态、运行记录、结果工件和可恢复历史。
  - 高影响操作应有明确审批和授权记录。
  - 多种工具入口应由同一个任务/权限控制面管理。
- **建议映射：** PRD-03 任务模型；PRD-04 Worker；PRD-04.5 执行安全；PRD-06 Artifact；PRD-06.5 工作台。
- **不应照搬：** 云端 VM、常驻代理和完整多渠道产品形态不属于 Bot V1 的必要条件。
- **后续核验：** 若出现官方 SDK 或开放协议，单独评估公开 API；不得依赖非公开接口。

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
