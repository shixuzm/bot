# 开源项目调研与复用决策

> **调研日期：** 2026-12-08  
> **范围：** GitHub、Gitee、GitLab、Codeberg/Forgejo、PyPI、官方项目文档与开放协议规范；按领域持续检索，不以单一平台或固定候选名单代表全网
> **用途：** 为 Bot 的 Provider、MCP、Agent、审批、Worker 和任务编排提供候选参考  
> **注意：** 本文是阶段性调研，不代表穷尽全网；仓库活跃度、许可证和版本均会变化，实际引入前必须再次核验。

## 1. 调研结论

Bot 当前不需要整体替换技术栈。建议继续以 Python + PydanticAI + MCP + 自有 Provider 契约为基础，采用“借鉴成熟实现、保留内部边界、按需引入依赖”的策略。

本轮明确结论：

1. **保留 PydanticAI 作为 Agent 起步框架。** 其 Deferred Tools 能表达工具调用审批和外部执行等待，但不能替代 Bot 自己的 TaskPackage 审查状态机、ReviewDecision 记录和分发授权。
2. **MCP 继续作为标准工具边界。** 参考官方 MCP Python SDK 的 Client/Server 与 stdio、Streamable HTTP、SSE 传输设计；当前项目已有 FastMCP 使用，不因 SDK 新版本出现就直接升级或同时引入多套 MCP 实现。
3. **Provider 层继续自有统一契约与 Adapter。** LiteLLM、llmai 可作为协议差异和 Provider 覆盖面的参考，但暂不整体引入网关或第二套 Provider 抽象。
4. **PRD-03 至 PRD-06 先实现轻量、可测试的本地流程。** 参考 PydanticAI Deferred Tools、Flower Shop Agents 和 LangGraph 的状态/工作流设计，不提前引入 Prefect、LangGraph 或大型多 Agent 框架。
5. **复用代码从严。** 本轮候选中，LiteLLM 的 GitHub API 许可证字段为 NOASSERTION，agent-orchestrator 未能从仓库 API 确认 SPDX 许可证；这两者只作概念参考，不复制代码、不作为依赖候选，除非后续完成许可证核验。

## 2. 候选仓库与适用性

| 项目 | 仓库 / 许可证信息 | 可借鉴内容 | Bot 当前决策 |
| --- | --- | --- | --- |
| PydanticAI | [pydantic/pydantic-ai](https://github.com/pydantic/pydantic-ai) · MIT | 类型化 Agent、MCP Toolset、Deferred Tools、人工审批和延迟执行 | **继续采用现有框架**；先研究现有能力，避免再引入一套 Agent Runtime |
| MCP Python SDK | [modelcontextprotocol/python-sdk](https://github.com/modelcontextprotocol/python-sdk) · MIT | 官方 MCP Client/Server、stdio、Streamable HTTP、SSE、协议版本与迁移实践 | **协议参考优先**；升级前做当前 FastMCP/PydanticAI 兼容矩阵和迁移测试 |
| FastMCP | [PrefectHQ/fastmcp](https://github.com/PrefectHQ/fastmcp) · Apache-2.0 | MCP Server/Client 生命周期、工具定义、传输和测试工具 | 当前项目已使用；**保留现有使用边界**，不与官方 SDK 的包名/版本混淆 |
| LiteLLM | [BerriAI/litellm](https://github.com/BerriAI/litellm) · GitHub API 返回 NOASSERTION | 多 Provider 请求映射、错误处理、参数差异和支持矩阵 | **只作架构参考**；许可证状态未核实前不复制代码、不新增依赖；其网关、路由、Key 池等超出 V1 |
| llmai | [presenton/llmai](https://github.com/presenton/llmai) · Apache-2.0 | 多厂商共享消息、工具、Schema 和响应原语 | **只作契约设计参考**；仓库规模和更新频率不足以单独作为生产依赖依据 |
| LangGraph | [langchain-ai/langgraph](https://github.com/langchain-ai/langgraph) · MIT | 显式状态图、条件边、暂停/恢复和工作流状态管理 | **暂不引入**；PRD-03/04 先用自有领域状态机，只有持久化恢复需求明确后再比较 |
| Flower Shop Agents | [wildflower-software/flower-shop-agents](https://github.com/wildflower-software/flower-shop-agents) · MIT | PydanticAI + FastMCP Worker 分工、审批闸门、审计日志、无真实 API Key 的 fake model 测试 | **重点参考示例**；不直接照搬业务代码，不因示例使用 Prefect 就把 Prefect 纳入 V1 |
| Multi-Agent Orchestrator | [hrsh-c0de/agent-orchestrator](https://github.com/hrsh-c0de/agent-orchestrator) · SPDX 未确认 | 任务状态、规划/执行/验证分层、审批节点 | **仅阅读架构思路**；许可证未确认，不复制源码或依赖 |
| Rojak | [StreetLamb/rojak](https://github.com/StreetLamb/rojak) · Apache-2.0 | 多 Agent 状态保存、MCP、人类介入和消息协作 | **历史设计参考**；仓库最近推送时间明显早于本轮其他候选，采用前须重新评估维护状态 |
| Azure Python Agent Demos | [Azure-Samples/python-ai-agent-frameworks-demos](https://github.com/Azure-Samples/python-ai-agent-frameworks-demos) · MIT | PydanticAI、MCP、Supervisor 和多框架对照示例 | **示例参考**；不将 Azure 专有服务变成 Bot 的必需依赖 |

许可证字段说明：表中许可证是本轮仓库元数据/项目声明的初步结果，不等于法律审查结论；尤其 LiteLLM 的 NOASSERTION 和未确认 SPDX 的仓库不能视为已获准复用。所有许可证需在实际复制、打包或分发前核对 LICENSE、NOTICE、依赖清单和具体文件版权头。

### 2.1 本轮补充候选（2026-12-08）

| 项目 | 仓库 / 许可证初筛 | 重点借鉴 | Bot 决策 |
| --- | --- | --- | --- |
| Cayu | [cayu-dev/cayu](https://github.com/cayu-dev/cayu) · Apache-2.0 | 长任务持久化、会话恢复、工具副作用审批、任务队列、隔离执行与运行状态 | **重点研究设计**；先对照 Bot 的 TaskPackage/Worker/Storage 边界，不直接替换 PydanticAI，也不照搬其完整 Runtime |
| AgentTeams | [agentscope-ai/AgentTeams](https://github.com/agentscope-ai/AgentTeams) · Apache-2.0 | Manager/Worker 协作、Matrix 房间消息、人类可见的协作过程、任务分工和审计 | **PRD-05/08 架构参考**；其 Kubernetes/Matrix 部署形态超出本地 V1，不作为直接依赖 |
| agentic-backoffice | [altanziya/agentic-backoffice](https://github.com/altanziya/agentic-backoffice) · MIT | 工具白名单、写入路径约束、人工批准、预算闸门、审计记录和真实任务评测 | **PRD-03/04 安全参考**；其 Claude Agent SDK/业务样例不直接引入 |
| llm_bridge | [SantanderAI/llm_bridge](https://github.com/SantanderAI/llm_bridge) · Apache-2.0 | 极简统一 LLMClient、薄 Adapter、可选厂商 SDK、Mock/Callable 后端 | **PRD-02 对照参考**；Bot 保留现有自有契约，比较接口差异后只吸收必要设计 |
| DeskAgent | [deskagent-ai/community](https://github.com/deskagent-ai/community) · AGPL-3.0（含 Plugin Exception，需逐项核对） | 本地优先、多模型、MCP Hub、Agent/Skill 配置和本地 UI | **只作产品功能参考**；AGPL 与插件例外需特别审查，不复制代码、不新增依赖 |
| BootAgent | [MaimoryLab/BootAgent](https://github.com/MaimoryLab/BootAgent) · Apache-2.0 | 桌面 Agent 管理、Provider 设置、环境检测、导入导出、任务中心、升级和发布包校验 | **PRD-07 产品/交付参考**；项目主要使用 Go/Wails，不复用其实现到 Python 内核 |
| WorkWit-AI-Agent（Gitee） | [crane-in-clear-sky/WorkWit-AI-Agent](https://gitee.com/crane-in-clear-sky/WorkWit-AI-Agent) · Gitee 页面自述 MIT，待核验 | 多模型、MCP 连接器、技能、沙箱执行和权限管理的产品组合 | **待核验候选**；先确认上游仓库、实际 LICENSE、提交历史和依赖；完成前只参考公开功能描述，不复制代码或引入依赖 |

补充说明：以上许可证为本轮公开仓库页面/项目声明的初筛信息；实际采用前仍须核对选定 commit 的 LICENSE、NOTICE、依赖和文件级版权。DeskAgent 的 AGPL-3.0 与 Plugin Exception 不能简化成普通宽松许可证；未完成法务/分发方式评估前仅作功能参考。候选仓库的活跃度、版本和许可证可能变化，阶段实施前重新核验。

## 3. 对 Bot 计划的具体更新

### 3.1 PRD-02：Provider 接入

- 继续以自有 `ProviderProfile`、`Protocol`、`Adapter`、`Registry`、`Factory` 和内部请求/响应契约为边界。
- 参考 LiteLLM 的 Provider 支持矩阵、参数映射、错误分类和兼容差异处理方式；不照搬其 Gateway/Proxy 架构。
- 参考 llmai 的共享消息与响应原语，但内部契约仍由 Bot 自己维护；不把第三方 SDK 类型泄露到 Agent 或 Domain。
- 保留 OpenAI Chat Completions 兼容协议作为首期 Adapter；其他协议必须有独立 Adapter、能力声明和契约测试。
- 对同一兼容协议至少使用两个独立 Mock 服务端验证行为差异；不以“能连通”代替兼容性验收。

### 3.2 MCP 工具接入

- 以 MCP 官方规范和官方 Python SDK 文档作为协议行为的首要依据。
- 参考 FastMCP 的工具定义、客户端生命周期和本地测试方式。
- 对 stdio、Streamable HTTP、SSE 的支持情况按实际 SDK 版本逐项验证，不把某个传输能力推定为所有版本都具备。
- 工具调用结果、错误、超时、取消和连接关闭都要有测试；外部 MCP Server 和工具描述均视为不可信输入。

### 3.3 PRD-03：TaskPackage 与人工审查

- 借鉴 PydanticAI Deferred Tools 的“暂停执行—等待人工决定—恢复执行”模式。
- Bot 的审批对象仍是版本化 TaskPackage 和 ReviewDecision；工具级审批只是更细粒度的二次防护，不替代任务级审批。
- 批准必须绑定 TaskPackage 版本/摘要；影响执行内容的修改必须使旧批准失效。
- 审批不能单独充当授权边界。执行端仍需验证用户权限、工具白名单、参数约束和操作范围；不得只相信客户端提交的“已批准”标记。
- 需要覆盖批准、驳回、修改后重新审批、重复提交、过期审批和未批准执行被拒绝等测试。

### 3.4 PRD-04 / PRD-04.5：Worker

- 先实现同进程、串行、隔离 Worker；参考 Flower Shop Agents 的窄职责 Worker、工具白名单和 fake model 测试。
- Worker 输入输出采用 Bot 自有稳定契约；执行后端可替换，不将 PydanticAI Agent 实例作为跨进程公共协议。
- 子进程隔离阶段再设计进程生命周期、超时、取消、崩溃回收和产物引用。
- 不因参考项目使用 Prefect、LangGraph 或其他调度器而提前引入；只有出现持久化恢复、长任务重启恢复等明确需求时再做技术选型。

### 3.5 PRD-05 / PRD-06：协作与结果汇聚

- 群聊消息应有发送者、接收者/频道、关联任务、时间、消息类型和可追踪 ID；消息通道不直接承担最终验收。
- 汇聚层按 TaskPackage 验收条件逐项评估，区分满足、未满足、无法判断；保留证据和产物引用。
- 可借鉴 LangGraph 的显式状态迁移和条件分支，但第一版继续使用轻量自有状态机，避免重复引入编排运行时。

## 4. 开源复用准入流程

每个候选组件按以下顺序评估：

1. **需求匹配：** 明确要解决的具体问题，先确认现有代码和标准库是否足够。
2. **来源与维护：** 核对官方仓库、默认分支、最近提交、发布节奏、活跃问题、安全公告和维护者。
3. **许可证：** 核对仓库 LICENSE、文件级版权头、NOTICE、传递依赖许可证及再分发义务；许可证缺失或不明确时默认不复制、不引入。
4. **技术兼容：** 核对 Python 版本、异步模型、协议版本、当前锁文件和依赖冲突。
5. **安全与供应链：** 检查漏洞、恶意包风险、构建脚本、下载行为、遥测和凭据处理。
6. **最小化复用：** 优先参考协议和设计；确有必要时只引入最小组件，不引入无关 Gateway、UI、数据库或云端服务。
7. **隔离验证：** 使用 Mock、fake model 和离线测试验证；真实凭据不进入测试。
8. **留痕：** 记录仓库 URL、选定 tag/commit、许可证、文件路径、改动说明、NOTICE 和本项目使用位置。

不得以 Star 数、宣传文案或“开源”标签替代维护、安全和许可证核查。

## 5. 本轮检索边界与待办

- 本轮检索覆盖 GitHub、Gitee、GitLab、PyPI 和官方协议/项目文档；Codeberg/Forgejo 已纳入检索范围，但本轮没有完成具体核心候选的源码和许可证核验。搜索结果不是穷尽全网，跨平台候选仍须按证据等级和准入流程复核。
- 本轮新增重点候选包括 Cayu、AgentTeams、agentic-backoffice、llm_bridge、DeskAgent、BootAgent，以及 Gitee 上的 WorkWit-AI-Agent；WorkWit 页面自述 MIT，但上游来源和实际许可证尚待核验。DeskAgent 明确标注 AGPL-3.0 与 Plugin Exception；其他许可证均须在选定 commit 上重新核对 LICENSE/NOTICE。
- 本轮没有从任何新仓库复制代码，也没有增加运行时依赖。
- PRD-02、03、04、04.5、05、06 和 06.5 开始前，分别对对应候选仓库的具体 tag/commit、源码文件、测试、依赖和许可证做二次审查。
- 公开发布前仍需生成完整第三方依赖许可证清单，并人工核对所有许可证义务；自动扫描只能作为辅助，不能替代法律/合规判断。

## 6. 多平台来源扩展与新增候选（2026-12-08）

本节用于纠正早期调研过度依赖 GitHub 的问题。来源平台与项目上游必须分别记录：托管平台上的镜像、只读副本或同步仓库，不计为独立上游项目。平台检索结果仅用于发现候选，不能代替源码、提交历史、许可证和依赖核验。

### 6.1 来源覆盖与证据等级

| 来源 | 本轮覆盖情况 | 可用证据 | 当前限制 |
| --- | --- | --- | --- |
| GitHub | 已覆盖 | 仓库、源码、提交、Release、LICENSE、Actions | 仍需按具体候选逐项核验 |
| Gitee | 已覆盖 | 项目页、仓库页面、部分 LICENSE/提交信息 | 镜像关系、文件级许可证及源码质量需进一步确认 |
| GitLab | 已覆盖 | 项目页、Topics、更新时间、部分仓库元数据 | 需继续读取源码、LICENSE、默认分支和提交历史 |
| Codeberg / Forgejo | 已纳入检索 | 平台及生态项目发现 | 本轮尚未确认足够的 Bot 核心候选；不能据此推断平台没有相关项目 |
| PyPI | 已覆盖 | 包说明、版本、上传时间、Python 要求、SPDX/Classifier、依赖元数据 | PyPI 元数据不是完整代码审查；仍需核对 sdist/wheel、上游仓库和许可证文件 |
| 官方项目文档/协议 | 已覆盖 | 规范文本、版本历史、迁移说明和安全要求 | 规范不是可直接复制的实现代码 |

证据等级定义：

- **A — 已核验实现**：已读取具体源码、测试、选定版本/提交、许可证及依赖；可进入复用评审，但仍须通过 Bot 自身测试。
- **B — 元数据/文档已核验**：可确认项目存在、用途和部分许可证/版本信息；只能作为候选，不能据此复制代码。
- **C — 发现线索**：仅搜索摘要、平台目录或项目自述；不得作为采用或许可证判断依据。
- **D — 排除/仅观察**：镜像重复、与需求不匹配、维护/许可证/安全风险不明，或无法获取可靠源码。

### 6.2 新增非 GitHub 候选

| 来源与项目 | 已确认信息 | 对应 Bot 领域 | 当前决策与证据等级 |
| --- | --- | --- | --- |
| Gitee — [SGME 拾光记忆引擎](https://gitee.com/freehul/sgme) | Gitee 项目页可检索到 Python 记忆引擎，涉及跨会话/多 Agent 记忆、技能和知识库；项目页展示更新信息。 | PRD-03 会话/记忆、PRD-06 证据与知识 | **B：重点研究设计**。仍须选定 commit，核验 LICENSE、代码、测试、存储格式、备份/删除语义和依赖；未完成前不复制代码、不引入依赖。 |
| Gitee — [WorkWit-AI-Agent](https://gitee.com/crane-in-clear-sky/WorkWit-AI-Agent) | Gitee 项目页自述 MIT，涉及 FastAPI、SQLite、多模型、MCP、沙箱和权限管理。 | PRD-03 审批、PRD-04 Worker、安全 | **B/C：待核验候选**。页面自述许可证不等于已核实 LICENSE；需要确认上游、文件内容、提交历史和许可证文本。 |
| Gitee — [AI Helper](https://gitee.com/xiweicheng/ai-helper) | 项目页显示浏览器 Agent、MCP 工具和多 Agent 相关能力及提交/标签信息。 | MCP 工具接入、工具调用、外部集成 | **B：组件设计参考**。需确认当前维护状态、许可证、代码实际语言/架构和可独立复用边界。 |
| Gitee — [a4agent](https://gitee.com/eogee/a4agent) | Gitee 页面显示多 Provider、MCP 和桌面任务管理；项目发布信息指向 GitHub 上游。 | PRD-02 Provider、PRD-07 桌面壳 | **B：镜像/上游对照**。不计为独立 Gitee 原创项目；以真实上游选定 commit 和许可证为准。 |
| GitLab — [opencode-memory](https://gitlab.com/ghavenga/opencode-memory) | GitLab 项目页描述为 OpenCode 会话的持久化语义记忆 MCP Server，并显示项目创建/更新时间信息。 | PRD-03 会话记忆、MCP、SQLite/向量检索 | **B：候选**。尚未完成源码、LICENSE、依赖和数据删除/迁移审查；不得仅凭项目描述认定安全或可复用。 |
| GitLab — [agents-govern-framework](https://gitlab.com/janipaijanen/agents-govern-framework) | 项目说明区分框架内容 CC BY-SA 4.0 与工具代码 MIT。 | PRD-03 TaskPackage 审批、审计治理 | **B：仅作治理设计参考**。内容与代码许可证不同；复制任何文件前必须按文件类别核验适用许可证和署名/相同方式共享义务。 |
| PyPI — [py-agent-framework](https://pypi.org/project/py-agent-framework/) | PyPI 页面列出 0.2.1、MIT、Python >=3.11、Alpha；提供基于 PydanticAI 的 SQLite/PostgreSQL 会话持久化、上下文管理和生命周期扩展。 | PRD-03 会话持久化、上下文压缩、事件钩子 | **B：高相关候选**。其 API/版本较早且处于 Alpha；先检查 sdist、上游仓库、测试和与当前 PydanticAI 锁定版本的兼容性。优先比较设计，不直接替换现有实现。 |
| PyPI — [mcp-agent](https://pypi.org/project/mcp-agent/) | 包页面描述 MCP 生命周期管理、可组合 Agent 模式及可选 Temporal 持久化工作流。 | MCP 生命周期、PRD-04 工作流恢复 | **B：生态候选**。须确认当前版本、许可证、上游源码、依赖规模和 Temporal 是否为必需依赖；不因功能覆盖而直接引入。 |
| PyPI — [opencode-memory](https://pypi.org/project/opencode-memory/) | 包页面描述本地 SQLite 元数据、FAISS 向量检索、MCP 接入和文件锁。 | PRD-03 记忆存储、MCP | **B：实现候选**。须核验包维护者与 GitLab 项目是否同源、版本对应、许可证、向量索引备份及 API Key 处理。 |

### 6.3 官方协议与标准来源

- [MCP 官方规范仓库](https://github.com/modelcontextprotocol/modelcontextprotocol)：规范、JSON Schema 和官方文档的权威来源。以选定的规范版本为准，不把“最新版”与当前项目 SDK 已支持版本混为一谈。
- [MCP 2026-07-28 规范](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/index.mdx)：本轮发现的规范版本包含无状态请求模型、每请求版本/能力元数据、server/discover 和 Tasks 扩展化等重要变化。Bot 当前依赖的 FastMCP/PydanticAI 版本是否支持这些变化必须单独核验，不能直接宣称已兼容。
- [MCP 2025-11-25 规范](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2025-11-25/index.mdx)：保留为较早稳定版本的兼容性对照。
- [MCP 官方 SDK 与版本说明](https://github.com/modelcontextprotocol/python-sdk)：用于检查 Python SDK 的 API、版本迁移和传输支持；SDK 版本不等于协议版本。
- [PyPI](https://pypi.org/)：用于核对发布版本、Python 要求、依赖和发行包；最终仍需与上游源码仓库及 LICENSE 对照。

### 6.4 对 Bot 计划的增量影响

1. **PRD-02 Provider**：继续自有 Provider 契约；跨平台搜索没有提供足够证据支持更换现有抽象。下一步应以多个真实 Provider 的 OpenAI-compatible 差异和 Mock 契约测试为主，而不是引入大而全网关。
2. **PRD-03 会话/记忆**：新增 SGME、py-agent-framework、opencode-memory 作为候选对照。先明确 Bot 自己的会话记录、摘要、记忆条目、索引、删除和导出边界；向量检索不是首期强制依赖。
3. **PRD-03 审批治理**：agents-govern-framework 的双许可证结构提醒我们必须区分文档内容、工具代码和依赖许可证；不能只给整个仓库填写一个 SPDX 标签。
4. **PRD-04 Worker/恢复**：mcp-agent 的可选 Temporal 路线可用于对照 durable workflow，但 Bot V1 仍先实现轻量本地状态持久化，不提前增加 Temporal 服务。
5. **MCP 兼容性**：新增规范版本变化跟踪项。每次 SDK 升级都需建立协议版本、SDK 版本、传输方式和能力支持矩阵；旧版本兼容测试不能被“最新规范”替代。

### 6.5 本轮未完成事项与禁止推断

- Codeberg/Forgejo 本轮没有完成具体核心候选的源码与许可证核验；这表示证据不足，不表示没有合适项目。
- Gitee/GitLab/PyPI 候选多数目前是 B 级或 C 级，不代表 A 级已核验实现。
- 搜索平台的项目数量、更新时间和介绍文字不能替代实际代码审查；镜像不能重复计数。
- 本轮没有复制第三方源码，没有增加运行时依赖，也没有批准任何新增依赖。
- 任何候选进入实际采用前，必须记录确切仓库、上游关系、tag/commit、文件路径、许可证、NOTICE、依赖影响、漏洞检查和 Bot 自身测试结果。

## 7. 参考链接

- [PydanticAI](https://github.com/pydantic/pydantic-ai)
- [PydanticAI Deferred Tools / Human-in-the-Loop](https://ai.pydantic.dev/deferred-tools/)
- [PydanticAI MCP Client](https://ai.pydantic.dev/mcp/client/)
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
- [MCP Python SDK v2 migration / release notes](https://github.com/modelcontextprotocol/python-sdk/releases)
- [FastMCP](https://github.com/PrefectHQ/fastmcp)
- [LiteLLM](https://github.com/BerriAI/litellm)
- [llmai](https://github.com/presenton/llmai)
- [LangGraph](https://github.com/langchain-ai/langgraph)
- [Flower Shop Agents](https://github.com/wildflower-software/flower-shop-agents)
- [Multi-Agent Orchestrator](https://github.com/hrsh-c0de/agent-orchestrator)
- [Rojak](https://github.com/StreetLamb/rojak)
- [Azure Python Agent Framework Demos](https://github.com/Azure-Samples/python-ai-agent-frameworks-demos)
- [Cayu](https://github.com/cayu-dev/cayu)
- [AgentTeams](https://github.com/agentscope-ai/AgentTeams)
- [agentic-backoffice](https://github.com/altanziya/agentic-backoffice)
- [llm_bridge](https://github.com/SantanderAI/llm_bridge)
- [DeskAgent](https://github.com/deskagent-ai/community)
- [BootAgent](https://github.com/MaimoryLab/BootAgent)
- [WorkWit-AI-Agent（Gitee）](https://gitee.com/crane-in-clear-sky/WorkWit-AI-Agent)

## 8. 本轮补充检索与技术路线收敛（2026-12-08）

本轮重点检索 GitHub、Gitee、PyPI 与官方项目文档，新增关注本地优先执行引擎、任务恢复、PydanticAI 模型扩展和审批安全。搜索结果用于发现候选；以下结论区分已读取仓库/许可证与仅由项目文档描述的能力。

### 8.1 新增候选与证据

| 项目 | 已核验信息 | 对 Bot 的价值 | 决策 |
| --- | --- | --- | --- |
| [Taskloom](https://github.com/PlainJane20/taskloom) | 已读取仓库 README 与 LICENSE；仓库当前 LICENSE 为 MIT。项目描述 Python asyncio 引擎、SQLite WAL、工作流状态、审批、快照恢复、取消和凭据隔离。 | 与 Bot 的本地桌面 Agent、人工审批、Worker、持久化状态高度相关。 | **重点参考架构，不直接复制实现**。先研究其 SQLite 状态/事件、审批、原子文件操作和恢复测试；其 Tauri/React UI 不纳入 Bot 当前内核。 |
| [agent-control-plane](https://github.com/jamarius-fortson/agent-control-plane) | 已读取 README、项目结构与 LICENSE；当前 LICENSE 为 MIT。项目描述零运行时依赖、SQLite 持久状态、DAG、审批、预算预留、操作登记与恢复。 | 可作为 PRD-03/04 轻量持久执行内核的对照样本。 | **重点研究最小实现**；先验证代码、测试和状态迁移，不直接引入依赖，也不因其支持 DAG 就把 DAG 加入 V1。 |
| [DBOS Transact Python](https://github.com/DBOS-project/dbos-transact-py) | 已读取 README 与 LICENSE；当前 LICENSE 为 MIT。依赖 Postgres 提供持久工作流、队列、去重和并发控制。 | 适合未来需要多进程/分布式任务和长时间恢复时比较。 | **V1 暂不采用**。Bot 是本地优先应用，当前没有 Postgres 服务依赖；保留为 PRD-08 或规模化阶段候选。 |
| [PydanticAI Deferred Tools](https://github.com/pydantic/pydantic-ai) | 官方文档提供 DeferredToolRequests/Results、ApprovalRequired、ApprovalRequiredToolset 与外部执行恢复机制。 | 可将模型提出的工具调用暂停并交给 UI/审批服务处理。 | **采用其作为 Agent 工具调用层的集成参考**；TaskPackage 级审批仍由 Bot 自己持久化和执行授权，不能仅依赖框架内存状态。 |
| [PydanticAI Custom Models / Providers](https://ai.pydantic.dev/models/overview/) | 官方文档支持 OpenAICompatibleProvider、OpenAIChatModel 和自定义 Model。 | 避免 Bot 同时维护完整的 HTTP/SSE 模型协议层和 PydanticAI 模型层。 | **已完成 PRD-02.3-A Spike，并由 ADR-001 选定 PydanticAI 原生 OpenAI-compatible Provider 作为唯一 Agent 主路径**；Bot ModelClient 桥接不并行实施，只有新 ADR 证明存在不可规避缺口时才重新评估。 |
| [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) | 已读取官方 SDK 仓库与 LICENSE；当前 LICENSE 为 MIT。官方 SDK 提供 MCP Client/Server，并覆盖 stdio、Streamable HTTP 等传输。 | 为 MCP 工具挂载提供标准协议实现，减少自定义协议维护。 | **继续使用官方 SDK**；按锁定 SDK 版本和目标 MCP 规范建立兼容矩阵，不能把 SDK 版本等同于协议版本。 |
| [LiteLLM](https://github.com/BerriAI/litellm) | 官方文档描述统一 Provider 参数、错误映射、路由、重试、回退和成本追踪。 | 适合网关化、多部署路由和大量 Provider 接入。 | **V1 不引入 Gateway/Router**。只参考 Provider 能力矩阵和错误映射；当前 PRD 明确不做自动重试、故障转移和 Key 池。 |

证据限制：
- Taskloom 与 agent-control-plane 的 LICENSE 文件已读取，但这不等于完成全量依赖许可证审计或安全审计。
- 对项目功能的判断主要来自仓库 README/官方文档；在复制任何代码前，仍需选定 commit 并逐文件检查源码、测试、NOTICE、依赖和安全记录。
- 本轮没有从候选仓库复制代码，没有新增运行时依赖。

### 8.2 技术路线建议（收敛版）

| 层 | V1 建议 | 不建议现在采用 |
| --- | --- | --- |
| Agent Runtime | 保留 PydanticAI，负责 Agent loop、结构化输出和模型工具调用 | 同时引入 LangGraph、CrewAI 等第二套 Agent Runtime |
| Provider 配置与管理 | Bot 自有 Profile、凭据引用、Registry、模型目录和能力来源模型 | 把 LiteLLM Gateway 当作 Bot 内核，或让 Agent 直接持有厂商 SDK |
| Provider 执行 | 先验证 PydanticAI 原生 OpenAI 兼容 Provider；只有能力不足时再实现自定义 Model/Adapter | 在未完成集成 Spike 前，直接重写一套完整 HTTP/SSE 运行时 |
| MCP | 官方 MCP Python SDK；工具白名单、最小权限和调用审计由 Bot 负责 | 自创 MCP 替代协议；默认信任任意远程 MCP Server |
| TaskPackage / Approval | Bot 自有、版本化、持久化的领域模型与审批记录；审批绑定不可变快照摘要 | 仅依赖 Agent 框架内存态审批或客户端传来的 approved 标记 |
| 本地任务存储 | 以 SQLite 作为 V1 持久化候选，事务更新状态、schema_version 迁移、事件记录和幂等键 | 首期引入 Postgres、Redis、消息代理或完整分布式工作流平台 |
| Worker | 先同进程串行；通过稳定 Handler/Worker 契约执行；任务状态可恢复 | 首期并发 Worker、自动重试副作用、任意 Python 代码执行 |
| 故障恢复 | 区分可安全重放、可幂等重放、结果未知需人工/外部核对三类操作 | 宣称外部副作用具有 exactly-once 保证 |
| 桌面桥接 | UI 与内核通过版本化、可测试的应用接口隔离；GUI 决定后再选 JSONL/本地 HTTP 等传输 | 在 UI 框架未定前锁定 Tauri 或特定 IPC 机制 |

### 8.3 对 PRD-02 的关键建议：避免双重模型抽象

当前 Bot 已有 ModelClient、ProviderAdapter 和自有 ModelRequest/ModelResponse/ModelStreamEvent 契约，而 Agent 框架已选 PydanticAI。若同时实现一套完整 HTTP/SSE Adapter，又把结果转换成 PydanticAI Model，可能出现两套重复的请求、响应、流式事件与工具调用映射。

建议按以下顺序决策：
1. 保留现有 PRD-02.1 契约，不在未评估前删除或破坏已落地代码。
2. 建立最小集成 Spike：用当前 Profile、Base URL、凭据引用和模型 ID 创建 PydanticAI OpenAICompatibleProvider + OpenAIChatModel，验证至少两个独立 OpenAI-compatible Mock 服务端。
3. 同时评估将现有 ModelClient 包装为 PydanticAI 自定义 Model 的代价，重点覆盖工具调用、流式终态、usage、取消和错误语义。
4. 选定一个 Agent 运行主路径；Provider Profile、凭据、安全校验和模型能力管理仍由 Bot 自己掌控。
5. 只有目标 Provider 不满足 PydanticAI 原生适配能力时，才实现独立自定义 Model/Adapter；不得为“架构统一”重复造 HTTP/SSE 解析器。
6. 任何方案都必须保证 Agent 核心不读取凭据明文、不依赖厂商 SDK 类型，并保留 Mock 测试能力。

### 8.4 对 PRD-03/04 的关键建议：本地持久化与副作用治理

参考 Taskloom、agent-control-plane、DBOS 和 PydanticAI Durable Execution 后，建议 V1 采用渐进式持久化：
- TaskPackage、版本快照、审批决定、Worker 指派、步骤状态、结果引用和审计事件写入本地持久化存储。
- SQLite 作为首期候选，明确事务边界、WAL/备份策略、schema_version 和迁移失败回滚；配置/凭据存储与任务数据库可分开，不能假设跨文件事务。
- 关键状态变更使用事务和唯一约束；为任务提交、审批决定和分派操作设计幂等键，重复请求返回既有结果或明确冲突。
- 执行前持久化“即将执行”状态；执行完成后持久化结果。进程在外部副作用后、写入完成状态前崩溃时，标记为结果未知/待核对，不自动重放。
- 对可重放的纯计算步骤、具备幂等键的操作、不可安全重放的外部副作用分别定义恢复策略。
- V1 不引入自动重试；后续若增加重试，必须按操作类别设置幂等性、退避、次数上限和人工恢复策略。
- 保持 PRD-04 首期同进程串行 Worker；SQLite 持久化不意味着必须立即实现并发队列或分布式 Worker。

### 8.5 对审批与工具安全的关键建议

- TaskPackage 级批准与工具调用级批准是两层控制：前者批准任务目标/计划/约束，后者对高风险具体副作用再次设闸。
- 审批记录绑定 task_id、package_version、canonical_digest、policy_version、decision、reviewer、created_at、expires_at；修改任何影响执行的字段后旧批准失效。
- 执行端必须重新读取持久化审批记录并验证摘要、版本、有效期、授权范围和当前策略；不接受客户端单方面提交 approved=true。
- PydanticAI Deferred Tools 可作为工具暂停/恢复的集成机制，但不是 Bot 的授权系统。
- MCP Server、工具定义、工具参数、工具结果和模型生成内容均按不可信输入处理；使用工具白名单、参数 schema、最小权限、凭据隔离和审计。
- 不把“用户批准”误当作沙箱。执行任意命令、访问文件或网络仍需独立的路径限制、命令白名单、超时、资源限制和进程隔离设计。

### 8.6 下一步验证任务

1. [已完成] PRD-02.3-A Spike 已通过并形成 ADR-001，确定原生 OpenAI-compatible Provider 为唯一 Agent 模型执行路径；后续只补齐正式入口、会话持久化、目标凭据绑定与生产回归，不并行引入 ModelClient 桥接。
2. PRD-03 编写前，基于 SQLite 设计 TaskPackage/ReviewDecision/TaskEvent 的最小持久化模型和迁移策略。
3. PRD-03/04 明确外部副作用的未知结果状态、幂等键与恢复/人工核对流程。
4. PRD-04.5 再评估子进程隔离、资源限制和沙箱后端；不将进程隔离等同于完整安全沙箱。
5. PRD-05 前评估群聊消息的持久化、顺序、关联 ID 和权限，不提前引入消息代理。
6. MCP SDK 升级前核验协议版本、传输支持、API 迁移、兼容测试与安全公告。

## 9. 用户指定参考项目专项调研（2026-12-08）

本章补充用户指定的 Grok Bot、Hermes Studio、OpenMAIC、BinLiAI、Omarchv AI、Text-to-CAD、DeepSeek-Reasonix、OpenClaw 2.0、Claude Code、DeepSeek Harness、MindCenter。参考用途是提炼可迁移的设计模式，不是将这些项目整体合并进 Bot。

### 9.1 已定位项目与可借鉴点

| 参考项目 | 可核验来源/状态 | 可借鉴内容 | 对 Bot 的采用边界 |
| --- | --- | --- | --- |
| Grok Bot | xAI 产品形态的公开介绍，以及社区替代实现；Grok Bot 本身不是可直接复用的开源代码库。 | 命名明确的常驻 Agent、持久任务、独立工作环境、Agent 间交接、用户审批、可学习的流程/技能。 | 借鉴产品模型，不复制其云 VM 方案；Bot V1 先本地任务持久化和串行 Worker。 |
| OpenSuperBot | https://github.com/wolfqing/OpenSuperBot；仓库 README 声明 MIT。 | 每个 Bot 独立工作目录/计算环境、凭据留在各自浏览器配置、Gateway 负责路由、容器隔离可选。 | PRD-04.5/安全阶段研究隔离模型；不得把“不同工作目录”当作强安全隔离。 |
| Hermes Studio | https://github.com/JPeetz/Hermes-Studio；README 声明 MIT，并说明其基于 hermes-workspace。 | 工作台聚合会话、技能、记忆、MCP、审批、计划任务、SSE 实时状态；Gateway API 与纯 OpenAI-compatible chat 能力分层。 | 主要作为 PRD-07 UI/运维工作台参考；不将其 UI 项目作为 Bot 内核依赖。需同时审查上游 hermes-workspace 的许可证与来源。 |
| OpenMAIC | https://github.com/THU-MAIC/OpenMAIC；LICENSE 已核验为 MIT。 | 多 Agent 角色协作、长任务会话、内容工件、编辑/撤销、PBL 里程碑、异步作业、技能跨入口调用。 | 作为 PRD-05/06 多角色协作和结果工件的参考；课程/幻灯片/教育业务不进入 Bot 通用内核。其当前运行栈包含 Node/pnpm/PostgreSQL，不代表适合 Bot V1。 |
| Text-to-CAD | https://github.com/earthtojake/text-to-cad；LICENSE 已核验为 MIT。 | 将专业领域工作流拆成 Agent Skill + CLI/独立工具 + 产物格式；跨 Claude、Codex、OpenClaw、Hermes 等 Agent 分发；有测试、安装/升级/移除文档。 | 作为未来外部技能/工具包的样板；Bot 应定义自己的 Skill/Tool manifest、版本、权限和兼容性，而非把 CAD 依赖放进核心。安装脚本和自动更新必须先做供应链审查。 |
| DeepSeek Harness（官方） | https://github.com/deepseek-ai/deepseek-harness；官方仓库声明 MIT，处于 Developer Preview，明确提示可能有破坏性兼容变化。 | Cordis 插件树、服务与类型化事件、可逆注册效果、Profile/Bundle 组合、模型/工具/会话/Agent Loop 都可替换；Python SDK 可嵌入。 | 高优先级架构研究对象。研究插件生命周期、服务注册、事件契约和最小 Profile；Bot 继续保持 Python 内核，借鉴接口思想，不因其 Cordis/Node 架构而整体迁移。 |
| DeepSeek-Reasonix | https://github.com/esengine/deepseek-reasonix；MIT；仓库公告称 2026-11-12 起归档、停止维护，最终版本 v2.61.0。 | 计划模式、逐步权限、禁止规则、文件修改前快照/按回合撤销、项目范围读写执行、模型可替换。 | 只作为历史设计样本与测试用例来源；不引入依赖、不直接复制代码，除非固定版本后重新审查。 |
| OpenClaw（用户称 OpenClaw 2.0） | 可明确核验的上游为 https://github.com/openclaw/openclaw；MIT。公开搜索中的 Openclaw-2.0 同名仓库存在多个不相关结果，不能据名称确认是官方 2.0。 | Gateway 控制面、插件 SDK、Skills 与 Bundle 分层、工具策略、Provider/Harness 插件化、MCP/A2A/ACP 等标准协议、会话和多渠道接入。 | 高优先级参考：重点研究插件 SDK 稳定边界、技能与可执行插件区分、工具策略和 Gateway。以官方 openclaw/openclaw 为基准，不跟随同名第三方仓库。 |
| Claude Code | Anthropic 官方产品/文档；不是可按 MIT 等开源许可整体复制的项目。 | 工具权限、hooks、subagents、MCP、会话上下文压缩、工作区隔离、人工确认与生命周期扩展。 | 仅参考公开文档和 Agent SDK 合法公开接口；不复制闭源实现，不依赖未公开协议。对 hooks/命令执行采用严格信任和权限边界。 |
| MindCenter | 当前检索到的明确结果是阿里云无影相关产品中的 MindCenter 任务岛/桌面入口，不是已确认的独立开源仓库。 | 集中查看运行任务、待审批动作、已完成结果、快速搜索、桌面浮动任务入口。 | 仅作为 PRD-07 任务中心交互参考；不能列为可复用开源代码。 |

### 9.2 名称尚未唯一确认的条目

以下名称未能通过当前公开检索唯一定位到用户意指的仓库/项目：
- BinLiAI：精确名称没有找到可信且唯一的项目结果。
- Omarchv AI：名称可能存在拼写/大小写差异，未能唯一定位。
- OpenClaw 2.0：存在多个同名或相近命名仓库；当前仅将官方 openclaw/openclaw 作为上游参考。
- MindCenter：目前定位到产品功能页面，而非独立开源仓库。

在收到准确链接前，不对上述未确认名称做功能推断，也不把它们列入可复用源码清单。

### 9.3 跨项目提炼的 Bot 架构能力

结合上述项目，Bot 的技术路线应补足以下能力，但按阶段交付：

1. **Agent 身份与工作空间（后续 PRD-05/06）**
   - Agent Profile 应包含稳定 ID、显示名称、职责/系统提示引用、模型配置引用、工具权限策略、工作区引用和记忆策略。
   - Bot 身份不等于安全边界；不同 Agent 若共享同一进程、文件系统或凭据，必须明确共享范围。
   - 每个 Agent 的会话、工作区、记忆和任务历史需有独立归属关系，跨 Agent 共享必须显式授权。

2. **插件与技能双层扩展（架构设计阶段）**
   - Skill：以声明式说明、流程指引和引用资料为主，不应因安装 Skill 自动获得工具权限。
   - Plugin：可注册运行时代码、Provider、Tool、Channel 或服务，必须有 manifest、版本、兼容范围、权限声明、生命周期和卸载清理。
   - Bundle：优先用于 Skills、MCP 配置和静态资源等低权限扩展；只有必须运行时代码时才允许 Native Plugin。
   - 核心仅提供稳定、版本化、最小化 SDK；插件不得依赖内部私有模块路径。
   - 插件加载前校验来源、manifest、路径、依赖和权限；不可信插件不在主进程直接加载。

3. **工具执行与工作区安全（PRD-04.5）**
   - 工具调用统一经过 Policy Engine：身份、任务、工具、参数、工作区、风险级别、审批和执行环境均参与授权。
   - 工作区路径必须规范化并防止路径穿越、符号链接逃逸；命令执行需超时、输出上限、环境变量过滤和进程终止策略。
   - 将“工具前后快照/撤销”作为文件工具能力，不宣称可以撤销任意 Shell 副作用。
   - 高风险动作应在执行前展示精确参数和影响范围；审批与工具调用摘要绑定。

4. **长任务与可观察性（PRD-03/04/06）**
   - 任务和运行记录持久化，支持暂停、取消、恢复、超时、用户接管和明确的终态。
   - 统一事件 envelope：event_id、task_id、agent_id、session_id、sequence、occurred_at、event_type、schema_version、payload。
   - UI 使用 SSE/事件订阅观察进度；断线后根据 cursor/sequence 补拉，不把 UI 连接生命周期等同于任务生命周期。
   - 对计划任务/定时任务设置独立开关、审计、重复触发幂等键和用户可见的运行记录；V1 不必实现常驻调度器。

5. **结果工件与撤销（PRD-06）**
   - 结果不仅是文本，还可以是文件、报告、表格、代码变更、导出包等 Artifact。
   - Artifact 需记录来源任务、创建 Agent、文件类型、摘要、大小、路径/存储 URI、版本、校验值和访问权限。
   - 支持预览、版本差异、明确的保存/导出和可恢复历史；撤销仅覆盖系统明确托管的变更。

6. **跨 Agent / 外部生态互操作（后续阶段）**
   - 优先使用 MCP、A2A、ACP 等公开协议或薄适配器；外部协议 DTO 与内部领域模型分离。
   - 任何外部 Agent、Gateway 或 Channel 均按不可信边界处理；身份认证、能力声明、权限映射、速率限制和审计不可省略。
   - 避免首期同时支持所有协议；每个新增协议必须有明确用例、兼容测试和维护责任人。

### 9.4 参考优先级

| 优先级 | 参考项目 | 研究主题 | 对应 Bot 阶段 |
| --- | --- | --- | --- |
| P0 | DeepSeek Harness、OpenClaw | 插件生命周期、SDK 边界、Provider/Harness 可替换、Skills 与插件分层 | PRD-00 架构约束；后续插件接口设计 |
| P0 | OpenSuperBot、Claude Code、DeepSeek-Reasonix | 权限策略、工作区隔离、计划审批、文件快照、撤销与命令风险 | PRD-03/04/04.5 |
| P1 | Grok Bot、Hermes Studio、MindCenter | 多 Bot 工作台、待审批队列、任务总览、计划任务、记忆与技能管理 | PRD-05/06/06.5 |
| P1 | OpenMAIC | 多 Agent 角色协作、长任务、结果编辑和导出 | PRD-05/06 |
| P1 | Text-to-CAD | Skill/Plugin/CLI 组合、跨 Agent 分发、专业工具产物 | 后续技能生态 |
| 仅历史参考 | DeepSeek-Reasonix | 代码代理交互和撤销思路 | 不作为依赖；项目已归档 |

### 9.5 开源复用准入与风险补充

- 仅“参考架构”时记录来源和设计启发；复制代码时必须固定 tag/commit、文件路径、许可证、版权声明、NOTICE、依赖树和本项目改动。
- MIT 项目也要保留许可证和版权声明；仓库主许可证不能自动覆盖其中的第三方依赖、素材、模型或外部服务条款。
- Claude Code、Grok Bot、MindCenter 等产品的公开功能说明只能用于设计参考；不将其闭源实现、商标、私有 API 或未公开协议当作可复用资产。
- DeepSeek Harness 明确声明未完成安全审计，且插件/模型生成代码可能访问其进程可见的资源；其安全说明不能被解释为“内置沙箱足够安全”。Bot 应独立执行最小权限、隔离、备份和插件审查。
- DeepSeek-Reasonix 已归档，不适合作为新依赖。
- OpenClaw 和 DeepSeek Harness 的接口均处于快速演进生态；Bot 只学习其接口分层，不直接追随内部 API。外部兼容必须由 Bot 自己的版本化契约和适配器保证。


### 9.6 名称确认后的专项更正（2026-12-08）

用户已确认准确名称为 **BinLiAI、Omarchy AI、OpenClaw**。本节优先级高于 9.2 中相关旧名称记录；旧记录保留作为调研过程，不再作为当前结论。

| 确认名称 | 已核验来源与事实 | 对 Bot 的借鉴 | 采用边界/状态 |
| --- | --- | --- | --- |
| BinLiAI | 已按精确名称及相关组合词检索 GitHub 仓库目录，当前未找到可唯一确认的项目。 | 暂无可核验的功能或架构结论。 | **待补充来源**。不得根据名称推断项目内容、许可证或维护状态；需要用户提供仓库链接或组织/作者信息。 |
| Omarchy AI | [omribenami/Omarchy-AI](https://github.com/omribenami/Omarchy-AI)。已读取 README 与 LICENSE；仓库声明 MIT，README 标注 Python 3.12+、pre-alpha，定位为 Omarchy/Hyprland 桌面 Agent Harness。README 描述后台 Task Runtime、任务规划与 Worker 路由、约 90 个类型化工具、系统命令入口、证据驱动完成验证、风险操作人工批准、后台监视任务，以及 Claude Code/Codex 等编码代理协作。 | PRD-03/04：任务验收条件与证据验证、后台任务状态；PRD-04.5：高风险操作审批、命令/系统工具权限、工作区与终端隔离；PRD-07：桌面任务入口与状态呈现。 | **重点架构参考，不作为 V1 依赖**。项目面向特定 Linux 桌面环境，且处于 pre-alpha；不得将其 Omarchy 命令、系统控制权限或安装方式直接移植到跨平台 Bot。MIT 仅是仓库主许可证初筛，实际复用仍须核验选定 commit、文件版权和传递依赖。 |
| OpenClaw | 官方上游 [openclaw/openclaw](https://github.com/openclaw/openclaw)。已读取 README 与 LICENSE；仓库声明 MIT。README 描述本地 Gateway 控制面，管理 sessions/tools/events/channel connections；模型与 Agent harness 可替换为插件，Tools、Skills、Plugins 分层扩展，并强调主机工具执行与 sandbox 配置的安全边界。 | PRD-00/后续插件设计：Gateway 控制面与执行面分离、插件化 Provider/Harness；PRD-04/04.5：工具策略、沙箱与不可信输入；PRD-05/06：会话、事件和渠道接入；外部集成优先采用稳定协议 Adapter。 | **高优先级架构参考，不整体引入**。本项目名称统一为 OpenClaw，不再称“OpenClaw 2.0”；以官方仓库为上游基准，不把第三方同名仓库视为官方版本。OpenClaw 运行栈与 Bot 当前 Python 技术路线不同，只吸收边界和设计，不跟随其内部 API。 |

#### 更正后的结论

1. Omarchy AI 已从“名称未确认”更正为已定位项目 omribenami/Omarchy-AI；其任务运行时、证据验收和风险审批应纳入 PRD-03/04/04.5 的后续设计对照。
2. OpenClaw 已从“OpenClaw 2.0”更正为官方项目 openclaw/openclaw；后续只用 OpenClaw 指代该上游。
3. BinLiAI 虽已确认用户给出的拼写，但目前仍未能唯一定位仓库。名称确认不等于项目来源已确认。
4. 本次只更新调研与需求映射，没有复制第三方代码、增加依赖或声称相关能力已经实现；实施前仍需固定版本并完成安全、许可证和兼容性审查。

### 9.7 全网扩展检索：Agent Runtime、可靠任务、协议与治理（2026-12-08）

本节补充本轮对 GitHub 官方仓库、项目 README 与官方文档的检索。检索范围覆盖 Agent SDK/Harness、工作流持久化、沙箱、MCP/A2A、可观测性、长期记忆和浏览器自动化。搜索结果用于建立候选清单，不等同于完整审计；维护状态、许可证、依赖和安全能力均须在实际选型时针对固定 commit 再核验。

#### 9.7.1 候选项目与可借鉴内容

| 项目 | 仓库/官方来源 | 可借鉴设计 | Bot 采用边界 |
| --- | --- | --- | --- |
| PydanticAI | [pydantic/pydantic-ai](https://github.com/pydantic/pydantic-ai) | 类型化 Agent、Provider 适配、能力组合、结构化输出、持久化/工作流集成 | 保持当前 Agent Runtime 主选；通过 Spike 验证接口，不将 Harness 的全部能力无差别引入 |
| LangGraph | [langchain-ai/langgraph](https://github.com/langchain-ai/langgraph) | Checkpoint、线程状态、暂停/恢复、人机协作和长流程状态持久化 | 作为状态机/恢复设计参考；V1 不再叠加第二套 Agent Runtime |
| DBOS Transact | [dbos-inc/dbos-transact-py](https://github.com/dbos-inc/dbos-transact-py) | 数据库驱动的 durable workflow、队列、步骤检查点、去重、并发/速率控制 | 当前 V1 优先 SQLite 自有持久化；只有明确需要 Postgres 与持久工作流时再做 PoC |
| Temporal Python SDK | [temporalio/sdk-python](https://github.com/temporalio/sdk-python) | 长时间运行的 Workflow/Activity、恢复、取消、类型化工作流 | 作为未来分布式/跨进程任务候选，不作为当前本地 V1 的强制基础设施 |
| Ledgence | [Ledgence/ledgence](https://github.com/Ledgence/ledgence) | 可复用 Worker、不可变程序包、任务租约、持久子流程、审批绑定到具体动作 | 借鉴 Worker 与工作流边界；评估其 Rust 服务与 Postgres 运行成本后再决定是否采用 |
| Agno | [agno-agi/agno](https://github.com/agno-agi/agno) | AgentOS 服务化、API/MCP 暴露、RBAC、审批、恢复/重放、持久执行和观测 | 参考服务层能力；不替换 Bot 现有 PydanticAI 主路径，且注意遥测配置和部署复杂度 |
| CrewAI | [crewAIInc/crewAI](https://github.com/crewAIInc/crewAI) | Crews 角色协作与 Flows 显式控制、状态和分支 | 只在 PRD-05 真实需要多角色协作时进行小规模对照；不提前引入自治多 Agent |
| OpenHands Software Agent SDK | [OpenHands/software-agent-sdk](https://github.com/OpenHands/software-agent-sdk) | Python/TS/REST SDK、可替换工作区、临时 Docker/Kubernetes 执行环境 | 作为 PRD-04.5 隔离执行参考；不将其工作区/运行时当作 Bot 内核依赖 |
| smolagents | [huggingface/smolagents](https://github.com/huggingface/smolagents) | 精简 Agent Loop、代码型工具调用、MCP/工具互操作、外部沙箱后端 | 仅参考最小 Agent Loop 与沙箱适配；模型生成代码必须在独立受限环境运行 |
| E2B | [e2b-dev/E2B](https://github.com/e2b-dev/e2b) | 通过 SDK 创建独立代码执行 Sandbox | 作为云端沙箱候选；评估服务依赖、数据驻留、网络出口和凭据注入，不默认依赖托管服务 |
| MCP Python SDK | [modelcontextprotocol/python-sdk](https://github.com/modelcontextprotocol/python-sdk) | 官方 MCP Client/Server SDK，stdio、Streamable HTTP、SSE 传输 | 优先采用标准 SDK；固定协议版本并做传输/权限/错误契约测试 |
| A2A | [a2aproject/A2A](https://github.com/a2aproject/A2A) 与 [a2aproject/a2a-python](https://github.com/a2aproject/a2a-python) | Agent Card、任务交互和跨语言 Agent 互操作 | 后续外部 Agent Adapter 候选；V1 不将 A2A DTO 直接作为内部任务模型 |
| Arcade MCP | [ArcadeAI/arcade-mcp](https://github.com/arcadeai/arcade-mcp) | MCP Server/Tool 开发框架 | 作为构建独立工具服务的参考；工具授权与 Bot Policy 仍由 Bot 控制 |
| Langfuse | [langfuse/langfuse](https://github.com/langfuse/langfuse) | OpenTelemetry 追踪、评估数据集、实验、成本/延迟分析和自托管 | 参考观测字段和评估流程；先定义 Bot 自有事件/Trace 契约，再决定是否集成 |
| Arize Phoenix | [Arize-ai/phoenix](https://github.com/Arize-ai/phoenix) | OpenTelemetry tracing、数据集、实验和评估 | 与 Langfuse 属同类候选，先做轻量对比，不同时引入两套观测平台 |
| CUAWright | [microsoft/CUAWright](https://github.com/microsoft/CUAWright) | 浏览器/桌面自动化、Playwright 脚本复用、VM 任务环境和基准测试 | 作为 PRD-07 或未来浏览器工具参考；不得让浏览器自动化绕过统一工具策略 |
| Prefect | [PrefectHQ/prefect](https://github.com/PrefectHQ/prefect) | Python Flow、重试、缓存、事件驱动和运行观测 | 作为工作流运维模式参考；不为 V1 引入完整调度平台 |
| AutoGPT | [Significant-Gravitas/AutoGPT](https://github.com/Significant-Gravitas/AutoGPT) | 可视化工作流、集成目录、API/MCP 工作流入口 | 仅参考产品能力与流程编辑；平台目录采用 Polyform Shield，Classic 等目录为 MIT，必须按目录区分，不可笼统视为全仓 MIT |
| OpenMemory / LongMemory | [Guo-astro/openmemory](https://github.com/Guo-astro/openmemory) | 本地优先、SQLite、记忆来源/时间信息、可解释检索 | 作为未来记忆层候选；先定义记忆生命周期、用户可控删除和来源溯源，不将记忆等同于 RAG |
| cognis-hermes | [cognis-digital/hermes](https://github.com/cognis-digital/hermes) | 标准库 + SQLite 的轻量长期记忆、时间元数据和检索 | 可用于轻量 PoC；不在 PRD-02/03 前加入长期记忆依赖 |
| AgentDock | [mjenkinsx9/agentdock](https://github.com/mjenkinsx9/agentdock) | 人工审批控制面、任务队列、Artifact、策略、SSE 和追加式审计时间线 | 作为 PRD-03/06/06.5 控制面参考；核实项目成熟度、维护与许可证后再决定 |
| AgentRelay | [foreleven/agent-relay](https://github.com/foreleven/agent-relay) | 渠道插件 Gateway 与 A2A/ACP Agent 后端解耦 | 作为未来 PRD-05 渠道适配参考；不把渠道协议塞进 Agent 内核 |
| OpenJiuwen Agent Protocol | [openJiuwen-ai/agent-protocol](https://github.com/openJiuwen-ai/agent-protocol) | MCP/A2A SDK、Agent 注册与授权/审计协议 | 作为协议与授权设计参考；逐个核验子 SDK 兼容性，不整体引入 |
| Traccia | [traccia-ai/traccia-py](https://github.com/traccia-ai/traccia-py) | OpenTelemetry 观测、评估、运行时治理和成本限制 | 作为治理能力候选；先定义可替换的 Telemetry Adapter，避免绑定单一 SaaS |
| Unharnessed | [unharnessed-agent/Unharnessed](https://github.com/unharnessed-agent/Unharnessed) | 极简工具表面、持久 Python REPL、ACP/MCP 组合 | 仅作为 Harness 设计样本；持久 REPL 风险高，不作为默认执行模型 |

#### 9.7.2 与此前指定项目的统一对照

以下此前用户提供或确认的参考继续有效，并与本轮候选一起纳入项目知识库：

- Grok Bot：参考常驻 Agent、云端工作环境、任务交接与记忆产品形态；不是可直接复用的开源代码库。
- Hermes Studio：参考 Gateway 工作台、审批、技能、MCP、任务看板和实时状态；需分别核验其上游运行时和依赖许可。
- OpenMAIC：参考多 Agent 协作、长任务工件、编辑与导出；教育业务不进入 Bot 通用内核。
- BinLiAI：目前仍未唯一定位，待用户提供仓库 URL/组织名；不推断架构或许可证。
- Omarchy AI（omribenami/Omarchy-AI）：参考后台任务、Worker 路由、证据验证、审批和浏览器/桌面自动化；README 标注 pre-alpha，系统级工具权限不可直接照搬。
- Text-to-CAD：参考跨 Agent Skill/CLI 组合和专业 Artifact；CAD 业务依赖不进入核心。
- DeepSeek-Reasonix：已归档，只作历史设计样本，不新增依赖。
- OpenClaw：参考 Gateway 控制面、插件发现/验证/加载/能力消费分层、Native Plugin 与 Compatible Bundle 区分、能力归属和渠道适配边界；插件 API 需固定 Host 版本并做兼容测试。
- Claude Code：仅参考官方公开文档和 SDK 接口，不复制闭源实现或依赖私有协议。
- DeepSeek Harness：参考类型化事件、插件化和可逆注册；Developer Preview 且官方安全说明强调审批/沙箱不能保证隔离。
- MindCenter：参考任务岛、待审批动作和任务状态交互，不作为已确认的独立开源代码库。
- OpenSuperBot：参考多 Bot 工作区、Gateway 协调和隔离思路；容器隔离可选不等于默认安全。

#### 9.7.3 归纳后的 Bot 技术路线

1. **保持单一内核路线：** Python + PydanticAI + Bot 自有 Provider/Task/Tool 契约。LangGraph、CrewAI、Agno、OpenHands、DeepSeek Harness 等不与当前 Agent Runtime 并列堆叠。
2. **先建立可恢复任务，而不是先建复杂编排：** SQLite 事务状态机、任务版本、步骤记录、幂等键、审批记录、审计事件、结果引用；明确未知副作用状态。Postgres/Temporal/DBOS/Ledgence 留作规模化门槛触发后的候选。
3. **把外部副作用与模型推理分开：** 模型负责提出结构化动作；Policy Engine 校验身份、任务范围、工具、参数、路径、网络、风险和审批；执行器在受限环境中执行并回传证据。
4. **插件先声明后执行：** 先解析 manifest/schema、版本范围、依赖、来源、权限和冲突；通过校验后才加载运行时代码。Native Plugin 与静态 Skill/Bundle 分离；插件不得直接导入核心内部模块。
5. **协议 Adapter 化：** MCP 先行；A2A/ACP 在出现真实跨 Agent/IDE 场景后增加。内部 DTO 不跟随外部协议字段漂移。
6. **统一可观测性：** 任务事件、模型调用、工具调用、审批、Artifact 和错误使用统一 correlation/task/run IDs；先输出结构化本地日志与 OpenTelemetry 兼容 Trace，再选择 Langfuse/Phoenix 等后端。
7. **证据驱动验收：** 每个 TaskPackage 声明验收条件；结果需要文件校验值、测试输出、工具返回、状态快照或人工确认等证据。模型自述不能作为唯一成功依据。
8. **V1 范围保持克制：** 不提前引入复杂 DAG、自治多 Agent、云端 VM、定时任务、事件 Watcher、长期记忆平台、完整 GUI 或多个观测后端。

#### 9.7.4 风险与准入门槛

- GitHub 搜索结果和 README 不能替代代码审查；所有候选在采用前检查最新提交、Release、Issues、安全公告、LICENSE、NOTICE、依赖锁文件和传递依赖。
- 不把“仓库主许可证”视为全部子目录、模型、素材、数据集、外部服务和依赖的许可证。
- AutoGPT 必须按目录区分许可证；Claude Code/Grok Bot/MindCenter 的产品能力不构成源码复用授权。
- MCP 官方 servers 仓库明确将自身定位为参考实现而非生产就绪；应以官方 SDK 和自身安全测试为准。
- 任意代码执行、浏览器控制、Shell、MCP 工具和插件都必须执行统一授权；审批、容器和沙箱均不能单独构成安全保证。
- 插件 manifest、远程模型目录、Agent Card、工具描述和外部事件均视为不可信输入；校验长度、Schema、路径、URL、权限和签名/来源后再使用。
- 新增依赖必须记录固定版本、许可证、依赖树、运行成本、数据流、安全威胁、替代方案和移除策略；没有明确收益时只记录架构参考，不加依赖。
- 本节记录的是检索与设计候选，不代表 Bot 已实现这些能力或已经通过对应测试。


## 9.8 新一轮全网开源仓库检索（2026-12-08）

> 本轮针对 Agent 工程、插件市场、Gateway、沙箱、持久工作流、长期记忆、浏览器自动化和可观测性补充检索。以下结论来自本轮实际读取的仓库 README 与根 LICENSE；不是完整源码审计。表中 SHA 为读取文件的 Git Blob SHA，不是 commit SHA，不应用作版本锁定。

| 项目 | 仓库 | 本轮核对文件/证据 | 根许可证 | 参考价值与 Bot 决策 |
| --- | --- | --- | --- | --- |
| SemaClaw | [midea-ai/SemaClaw](https://github.com/midea-ai/SemaClaw) | README（blob ee6feba）、LICENSE（91f3f1f） | MIT | 四层插件、默认关闭的插件市场、PermissionBridge、DAG Teams、可复用 Workflow；优先做插件生命周期和审批源码分析，不迁移 Node Runtime |
| DeepClaw | [shell-nlp/deepclaw](https://github.com/shell-nlp/deepclaw) | README（9da09a9）、LICENSE（f49a4e1） | Apache-2.0 | FastAPI、AG-UI、LangGraph checkpoint、知识库/技能/渠道和人工审批；作为一体化工作台对照，不替换 PydanticAI |
| ContextForge | [IBM/mcp-context-forge](https://github.com/IBM/mcp-context-forge) | README（95668b0）、LICENSE（261eeb9） | Apache-2.0 | MCP/A2A/REST/gRPC 注册代理、治理、插件与 OpenTelemetry；未来 Gateway 候选，V1 不引入 |
| E2B Runtime | [e2b-dev/runtime](https://github.com/e2b-dev/runtime) | README（da8a1e7）、LICENSE（ec47fef）、docs/ARCHITECTURE.md（b79480d） | Apache-2.0 | Firecracker microVM、快照恢复、控制面/数据面；作为 PRD-04.5 强隔离研究对象，不直接引入大型基础设施 |
| Skyvern | [Skyvern-AI/skyvern](https://github.com/Skyvern-AI/skyvern) | README（e03edb1）、LICENSE（0ad25db） | AGPL-3.0 | LLM + 视觉驱动浏览器工作流；仅作浏览器工具架构参考，代码复用需专项评估 AGPL 义务 |
| DBOS Transact Python | [dbos-inc/dbos-transact-py](https://github.com/dbos-inc/dbos-transact-py) | README（0673b0f）、LICENSE（fbfc96b） | MIT | Postgres 持久化工作流与队列；V1 SQLite 本地优先，不引入 Postgres 工作流服务 |
| Hatchet | [hatchet-dev/hatchet](https://github.com/hatchet-dev/hatchet) | README（85e29a5）、LICENSE（29a2ac2） | MIT | 后台任务、Agent 工作流和持久调度；未来 Worker 扩展对照，V1 不增加分布式队列 |
| Restate | [restatedev/restate](https://github.com/restatedev/restate) | README（6ef1566）、LICENSE（82a6833） | BSL 1.1 | Durable Execution 和恢复语义有参考价值；不能当作 MIT/Apache 宽松许可项目，代码复用前必须核验 BSL 使用授权 |
| Mem0 | [mem0ai/mem0](https://github.com/mem0ai/mem0) | README（c71164f）、LICENSE（d20d510） | Apache-2.0 | 长期记忆提取、更新和检索；隐私、过期、冲突和删除策略未定前不接入 |
| Letta Code | [letta-ai/letta-code](https://github.com/letta-ai/letta-code) | README（6b09e5e）、LICENSE（e72f5de） | Apache-2.0 | Stateful Agent、记忆块、MemFS、Skills、Subagents、Hooks 和权限；作为长时 Agent 研究对象，自修改和远程计算能力不进入 V1。旧仓库 letta-ai/letta README 指向此当前代码仓库 |
| Graphiti | [getzep/graphiti](https://github.com/getzep/graphiti) | README（4e64c5b）、LICENSE（5feb0d9） | Apache-2.0 | 时序知识图谱、事实来源、增量更新和历史查询；未来可追溯记忆候选 |
| Cognee | [topoteretes/cognee](https://github.com/topoteretes/cognee) | README（f59ba46）、LICENSE（fd57f68） | Apache-2.0 | 自托管 Agent 记忆与知识图谱；需审查图存储、模型和传递依赖成本 |
| Opik | [comet-ml/opik](https://github.com/comet-ml/opik) | README（f5c7dd7）、LICENSE（97fbc6c） | Apache-2.0 | Agent tracing、LLM 评估、数据集和生产监控；先建立 Bot 自有 Trace/Event 契约，再评估是否采用 |

### 9.8.1 本轮检索后的优先级

1. **SemaClaw：** 插件分层、插件默认关闭、PermissionBridge、Workflow 与 DAG 执行边界。
2. **DeepClaw：** AG-UI 事件、LangGraph checkpoint、审批挂点和一体化部署边界。
3. **ContextForge：** MCP/A2A 网关注册、授权、插件和可观测性；只研究协议治理，不在 V1 部署网关。
4. **E2B Runtime：** Firecracker microVM 架构、快照恢复、控制面/数据面与不可信代码威胁模型。
5. **DBOS/Hatchet/Restate：** 对比持久执行、任务队列、恢复和幂等语义；不在当前 SQLite V1 同时引入。
6. **Letta Code/Mem0/Graphiti/Cognee：** 分别分析 Agent 自管理记忆、记忆提取、时序知识图谱和知识图谱构建；先制定记忆数据治理策略。
7. **Skyvern：** 浏览器自动化与视觉工作流；重点审查页面注入、域名限制、敏感动作审批和 AGPL 许可。
8. **Opik：** Trace、评估和质量监控；优先提炼字段与测试方法，不部署完整观测平台。

### 9.8.2 风险与限制

- 本轮读取 README 与根 LICENSE，不代表已核对所有目录、依赖锁文件、传递依赖、漏洞、子组件和素材许可。
- SemaClaw README 描述的功能需进一步对照源码、测试和发布版本；不得将 README 的能力列表直接当作安全保证。
- DeepClaw 依赖 LangGraph、PostgreSQL/pgvector 等一体化技术栈，Bot 只抽取必要机制，不整体复制其部署形态。
- E2B Runtime 是完整微虚拟机基础设施，不是可随手添加的 Python 沙箱依赖；其部署、内核、网络和运维成本需单独评估。
- Skyvern 根 LICENSE 为 AGPL-3.0；Restate 根 LICENSE 为 BSL 1.1。两者均不得按 MIT/Apache-2.0 项目处理。
- DBOS 的 Python README 明确以 Postgres 为基础；不符合当前 SQLite 本地 V1 的最小部署目标。
- Letta Code 当前代码仓库以 README 明确指向 letta-ai/letta-code；旧 letta 仓库不应再作为主要源码审查入口。
- Mem0、Letta Code、Graphiti、Cognee 不应被视为可互换的“记忆插件”；其数据模型、依赖、隐私与删除语义不同。
- Opik 是完整观测/评估平台，当前只参考数据模型和评估方法，避免为 V1 引入额外服务。
- 新增项目的源码级解析、固定 commit、测试运行、依赖扫描和文件级许可审计仍待完成。

## 9.9 Pachat 与 Pachca OpenAPI 补充检索（2026-12-08）

> 本节区分产品参考与代码参考。Pachat 官方页面明确表示其不是开源 AI Agent 工作空间；Pachca OpenAPI 是公开 GitHub 仓库。本轮读取了 Pachca OpenAPI 的英文 README、根 LICENSE、根 package.json 与 packages/spec/package.json，并固定本轮查询到的上游 main 最新提交。该记录不是完整源码、安全或法律审计。

| 项目 | 地址/版本证据 | 许可/性质 | 已核对内容 | 参考价值与决策 |
| --- | --- | --- | --- | --- |
| Pachat | [官方网站](https://pachat.ai/)；2026-12-08 页面检索 | 非开源 SaaS 产品；官方 FAQ 明确说明不是自托管开源软件 | 官方产品页、AI Agent Workspace 用例、FAQ | 群组式多 Agent 协作、Agent 交接与互相核验、人工作最终决定、最小必要信息共享。只作产品机制参考，不复用代码，不将其服务作为 Bot 依赖 |
| Pachca OpenAPI | [pachca/openapi](https://github.com/pachca/openapi)；main 提交 44fd1f9fd19c86a5b48a4c9a583adaec3eb0dffc（2026-12-07） | 根 LICENSE：MIT | README.en.md、LICENSE、package.json、packages/spec/package.json | TypeSpec 为 API 单一描述源，生成 OpenAPI、CLI、SDK（TypeScript/Python/Go/Kotlin/Swift/C#）、MCP manifest/tool set、Agent Skills、n8n Node 和文档；CI 检查生成物同步。只借鉴契约生成和权限表达，不引入整套工作区或 Pachca 服务依赖 |

### 9.9.1 Pachat：多 Agent 群组协作产品参考

- Agent 以群组成员身份参与同一任务讨论；不同 Agent 可带入各自工具和记忆。
- 群组任务可由不同 Agent 分工，另一个 Agent 承担检查/反驳角色；人类查看过程并作最终决定。
- 官方说明支持 link-only 群组与公开群组；这些是其 SaaS 产品机制，不应直接推导为 Bot 的默认网络/多租户架构。
- 官方强调只分享回答当前问题所需的信息，账号凭据等私密信息不应出现在群组中。
- 对 Bot 的映射：PRD-05 内部消息/Worker 互通、PRD-03 审批与任务状态、未来协作工作台。
- 不应照搬：不将 Pachat 当作开源仓库或可自托管依赖；不把 Agent 群聊发言当作审批记录、任务终态或可验证证据；不提前引入云端多租户服务。
- 主要公开证据：[Pachat 产品页](https://pachat.ai/)、[AI Agent Workspace](https://pachat.ai/use-cases/ai-agent-workspace)。官方明确回答其不是开源 AI Workspace。

### 9.9.2 Pachca OpenAPI：契约优先与 Agent 工具生成

- 仓库：[pachca/openapi](https://github.com/pachca/openapi)，main 提交：44fd1f9fd19c86a5b48a4c9a583adaec3eb0dffc。
- 根许可证：MIT（已读取根 LICENSE）；不代表所有外部服务、第三方依赖和用户数据均由该许可证覆盖。
- README 描述以 TypeSpec 作为 API 描述源，生成 OpenAPI、CLI、多个语言 SDK、MCP 工具清单、Agent Skills、n8n 集成和文档。
- MCP 工具按 API 方法组织，工具可见性会受到员工角色、工作区套餐和 Token 类型/权限影响；Agent Skills 负责多步骤操作知识，不替代 API/权限校验。
- CLI 提供 API 目录和方法描述能力，适合 Agent 在运行时发现命令、参数和接口文档。
- packages/spec/package.json 暴露 MCP 核心、工具和 manifest/schema，并包含 manifest 生成、类型检查与评估脚本；根 package.json 有生成同步、MCP manifest、文档格式和路由检查脚本。
- 仓库 README 说明 MCP Server 实际运行于 Pachca 后端；此仓库包含工具定义/manifest 等客户端工程材料，不应误认为完整托管 MCP 服务端实现也在仓库内。
- 对 Bot 的借鉴：建立单一契约源；自动生成/校验对外 Schema 与工具描述；将权限范围明确表达在工具元数据和授权流程中；Skills 与工具权限分离。
- 不应照搬：不为此将 Bot 主技术栈迁移至 Bun/TypeScript；不把 Pachca 的企业通讯 API 作为 V1 默认渠道；不未经独立评估引入整套 SDK、CLI、n8n 与插件生态。

### 9.9.3 许可、风险与审查边界

1. Pachat 没有可供本轮复用的开源应用源码；只引用其公开产品行为和文档，不把产品页面描述当作可复用代码。
2. Pachca OpenAPI 根 LICENSE 为 MIT；仍需检查具体文件来源、传递依赖、生成物来源、SDK 子包和发布物许可，不能只凭根 LICENSE 完成法律审查。
3. Pachca MCP 工具按账号角色、套餐和 Token 权限裁剪；Bot 应验证实际授权结果，不能仅凭 manifest 中出现某工具就认为已获授权。
4. 自动生成物必须与契约源同步；CI 应检测漂移、Schema 兼容性和破坏性变更。
5. 多 Agent 协作必须防止跨成员/群组上下文泄露、恶意消息诱导和不可信 Agent 输出传播；敏感信息按最小必要原则共享。
6. 本轮没有引入任何依赖，没有复制代码，也没有执行 Pachca 服务端集成测试；后续若计划接入，需另行定义用户授权、数据范围、Token 生命周期和撤销策略。

### 9.9.4 对 Bot 的优先审查方向

1. Pachat：将群组/线程、执行者/审查者角色、任务交接、人工决定和最小信息共享映射到 PRD-05/PRD-03 的自有契约；重点验证审批身份和上下文隔离。
2. Pachca OpenAPI：研究 TypeSpec 单一事实源、MCP manifest/schema 生成、工具权限描述、SDK/CLI 一致性检查；优先提炼契约生成测试，不迁移其整套技术栈。

本轮完成的是产品与仓库公开资料核对，不代表完成源码调用链、测试运行、依赖漏洞扫描或法律审计。


## 10. Agent Autoloop：事件驱动后台任务循环（2026-12-08）

参考仓库：[KKKKhazix/agent-autoloop](https://github.com/KKKKhazix/agent-autoloop)。本轮已阅读项目 README、协议文档 `docs/protocol.md`、`SECURITY.md` 和根目录 `LICENSE`。仓库根许可证为 MIT（Copyright 2026）；这是初步许可证核验，不代表已完成传递依赖、文件级版权和供应链审查。

### 10.1 可借鉴机制

- **事件统一入口：** 外部事件、定时触发、到期复查和人工回答统一转为事件，再由规则匹配到任务/Agent；Bot 可沿用统一版本化 Event Envelope，不让事件正文决定执行者、工作区或权限。
- **事项与执行轮次分离：** 一项长期任务可包含多次短执行轮次；Agent 每轮结束后释放进程，任务本身继续保持等待、阻塞或待人工决策状态。
- **暂停后恢复：** Agent 需要人工选择时提交结构化回执并结束当前轮次；用户回答成为新事件，再恢复原任务/会话。等待期间不占用 Agent 进程或持续消耗模型 Token。
- **轻量可替换接入：** 事件源、Agent 启动器、通知通道和交付流程通过窄协议解耦；可借鉴“命令行 Agent 适配器”降低对特定 SDK 的依赖。
- **规则驱动分派：** 任务到 Agent、工作目录、Skill 和权限的映射来自可信规则，而不是外部事件或网页/Issue 正文。
- **可追踪任务事实：** 事件、轮次、回执、卡片和人工回答应有稳定 ID、关联关系和可恢复状态；Bot 应将其映射到自有 TaskPackage、TaskRun、Approval、AuditEvent 和 Artifact，而非照搬对方数据模型。

### 10.2 对 Bot 的阶段映射

| Bot 阶段 | 补充设计与验收方向 |
| --- | --- |
| PRD-00 | 定义 Event Envelope、规则/策略边界、插件协议与内核解耦；事件内容只能作为不可信资料 |
| PRD-03 | 任务事项与执行轮次分离；人工提问、批准/驳回、过期与恢复均持久化；审批绑定精确 TaskPackage 版本和动作摘要 |
| PRD-04 | Agent 每轮采用有界执行轮次；保存回执和步骤状态；等待用户时结束当前轮次并释放活动资源；恢复时创建新 RunAttempt，验证幂等键与外部副作用未知状态。OS 子进程隔离归 PRD-04.5 |
| PRD-05 | 通知通道可插拔；卡片回答转为带身份、任务关联和过期策略的事件；通道不可成为权限授予方 |
| PRD-06 | 交付流水线作为受策略约束的 Worker/Adapter；PR 审查、CI、合并、发布和部署核验分别记录证据与终态 |

### 10.3 必须吸收的安全教训

Agent Autoloop 的安全说明明确区分规则提示与实际权限边界：`askFirst` 属于提示要求，不能单独阻止 Agent 违背要求；自定义 command 也不会自动限制任意程序权限。其插件属于安装者信任的本地代码，且同一系统账号下的进程隔离有限；卡片链接持有者可在有效期内回答对应卡片。因此 Bot 必须进一步落实：

1. **Policy 在执行端强制执行：** 高风险动作由独立 Policy/Approval 校验；不得仅靠 System Prompt、Skill 指令或 UI 按钮实现授权。
2. **审批不可伪造或重放：** Approval 绑定用户身份、TaskPackage 版本/摘要、具体动作、目标资源、有效期和一次性 nonce；执行端再次核验，内容变化使审批失效。
3. **插件默认不可信：** 安装/发现不等于信任；加载前检查来源、版本、依赖、manifest、权限和路径；不可信代码不得在核心进程或持有主凭据的同一安全域运行。
4. **通知凭据最小化：** 卡片 Token 采用高熵、短时效、单用途、可撤销设计；回答操作仍须验证用户身份和任务权限，不能仅凭 URL 持有权批准敏感动作。
5. **命令执行隔离：** Worker 使用受限工作区、独立进程/系统身份或沙箱；限制文件、网络、环境变量、凭据、资源和进程生命周期。
6. **外部内容防提示注入：** Issue、Webhook、网页、消息和 Agent 回执均视为不可信输入；只允许它们提供任务资料，不允许改变规则、权限、目标或执行器。

### 10.4 当前采用决策

- **重点参考设计，不整体引入。** Bot 保持 Python + PydanticAI 的唯一 Agent Runtime、SQLite 持久化与自有 TaskPackage/Policy/Approval/Worker 契约。
- 不将 Agent Autoloop 的 TypeScript/Node Runtime、规则格式、插件 API、通知实现或数据库模型直接作为 Bot 依赖。
- 其“事件驱动 + 短轮次 + 持久事项 + 人工事件恢复”可作为 PRD-03/04 的重点设计对照；只有在对应阶段完成协议、状态迁移、安全和故障恢复审查后才进入实现。
- 本轮未复制代码、未增加运行时依赖，也未改变当前 PRD-02.1 开发状态。

## 11. T3 Code、ARCO 与 Arco 生态专项参考（2026-12-08）

本节把名称相近但目标不同的项目分开研究。结论是**吸收架构机制与工程方法，不整体复制产品、Runtime 或技术栈**。本轮仅更新研究和计划，没有复制源码、增加运行时依赖或改变 PRD-02 的实现状态。

### 11.1 T3 Code：Agent 控制平面、服务端执行与多端协作

参考：
- [T3 Code 官方仓库](https://github.com/pingdotgg/t3code)（仓库标注 MIT）。
- [T3 Code 架构说明](https://github.com/pingdotgg/t3code/blob/main/docs/internals/01_architecture.md)。
- [T3 Code ACP Provider 指南](https://github.com/pingdotgg/t3code/blob/main/docs/user/providers-acp.md)。
- [T3 Code Worktrees 指南](https://t3code.org/guides/worktrees)。
- [T3 Code Provider 架构与适配规则](https://github.com/pingdotgg/t3code/blob/main/docs/internals/03_providers.md)。
- [T3 Code Connection Runtime](https://github.com/pingdotgg/t3code/blob/main/docs/internals/09_connection-runtime.md)。
- [T3 Code Environment Auth](https://github.com/pingdotgg/t3code/blob/main/docs/internals/04_environment-auth.md)。
- 本轮源码核对基线：T3 Code `v0.1.15` 发布准备提交 `d6af543d8fe027daae8034d1edc6daa10ba3768b`（2026-12-08）；引用的 `main` 源码会继续变化，正式复用前必须重新固定 tag/commit。

可借鉴机制：

1. **服务端拥有执行环境。** Provider/Agent 进程、终端、Git、工作区、检查点、持久状态都由拥有工作区的服务端管理；Web/桌面/移动端是受认证的控制客户端。客户端不得把自身文件系统、凭据或机器状态冒充成服务端环境。
2. **一个版本化契约，多端共享状态。** 客户端通过明确的类型化 RPC/事件订阅获取所需状态；连接认证不等于对所有方法授权，必须逐方法检查作用域和权限。
3. **Provider Driver 可插拔。** 不同 Agent/Provider 的协议与特性放在适配器后，编排层读取能力声明，不通过厂商名称写死行为。
4. **持久意图与副作用分离。** 先在事务内提交命令事件、投影、回执和 Outbox，再由事务外 Effect Worker 执行网络/进程/Git 等副作用并回传结果。命令确认代表意图已持久化，不代表外部副作用已完成。
5. **执行完成与后处理完成分离。** Agent Turn 结束、检查点生成、差异计算和 Git 同步是不同里程碑；晚到的后处理不能伪装成 Agent 仍在运行。
6. **检查点与工作区隔离。** 每个任务/会话可拥有隔离工作区；快照不应为了保存状态污染用户分支。恢复工作区时必须同时考虑 Agent 会话是否能够回滚。
7. **远程环境是独立信任边界。** 远程访问使用明确身份、认证通道、环境归属和撤销机制；网络连通不等于拥有执行权限。
8. **外部 Agent 协议单独适配。** T3 的 ACP 用于控制外部编码 Agent；它不是模型 Provider API，也不替代 Bot 的 ModelRequest/Response/StreamEvent 契约。ACP 版本协商、命令参数数组、Agent 安装来源审查和权限模式值得作为未来 AgentRuntimeAdapter 的参考。
9. **事务实现已在源码中交叉验证。** `apps/server/src/orchestration-v2/EventSink.ts` 的 `commitCommand` 路径先通过 CommandReceiptStore 对 commandId 做幂等预留，再写入规范化事件、应用投影、写入 Outbox、更新回执，并在事务提交后发布事件/唤醒副作用 Worker。重复 commandId 返回既有回执和事件，不重复执行写入。
10. **副作用 Worker 的恢复与租约。** `apps/server/src/orchestration-v2/EffectWorker.ts` 显示 Worker 领取 Outbox 任务后通过 workerId/租约限制结算权，执行失败按次数与退避策略 retry，失去租约不能擅自完成；部分进程绑定副作用在无法安全重试时进入终态失败/恢复处理。单线程中的运行中副作用会阻塞后续副作用，属于 T3 的线程级顺序语义，不能直接转成 Bot 的并发任务取消策略。
11. **命令回执语义必须清晰。** 持久化 ACK 代表命令意图已被接收/提交，不代表 Provider、检查点或 Git 等外部效果已完成；Bot 应分别暴露 CommandReceipt、Effect 状态和最终 Task/Attempt 状态。
12. **实现参考不等于依赖。** T3 使用 TypeScript/Effect/SQLite 等自身技术栈；Bot 只吸收事务边界、幂等键、Outbox、租约、回放和状态机不变量，继续以 Python 自有契约实现。

13. **Provider 能力与实例隔离。** T3 的 Provider 专项要求只声明上游真实支持的能力，不伪造 rollback/steering/approval 等行为；账户、会话、目录和凭据按 Provider 实例隔离，不能只按 Driver 类型共享状态。
14. **协议回放优先于猜测。** 使用真实脱敏 transcript 回放真实 Adapter、Orchestrator 与 Projection；手写协议帧只适合纯逻辑和异常边界测试。健康探测不得意外启动会话、Hook、MCP Server 或登录流程。
15. **客户端同步正确性。** 单一 Connection Supervisor 管理重试；连接状态和订阅同步状态分离；cursor 仅在事件成功应用后推进；重连不自动重放写操作；不完整快照中缺失的行不能直接推断为删除。

对 Bot 的采用：
- PRD-00：固定“内核/服务端拥有任务事实与执行权，客户端只展示和提交命令”的边界。
- PRD-03/04：采用事务化事件与 Outbox、执行轮次/后处理分离、任务工作区隔离和可恢复检查点。
- PRD-04.5：借鉴工作区/进程隔离的分层，但不把 Git worktree 等同 OS 沙箱。
- PRD-06：将检查点、Diff、Artifact 与结果证据绑定到任务版本和 Attempt。
- PRD-07：统一客户端连接状态、事件订阅和重连，不在 UI 本地推断权威状态。
- PRD-08：借鉴远程环境身份、作用域授权、撤销和服务端执行归属。
- PRD-02：只把 ACP 记录为未来可选的 Agent Runtime 接入协议，不纳入当前模型 Provider 层。

不照搬：
- 不移植 T3 的 TypeScript/Effect/Electron 技术栈，也不把 Bot 的 Python Agent 内核替换成 T3。
- 不把 T3 的 Provider/Agent 进程凭据模型与 Bot 的模型 Provider 凭据混为一谈。
- 不默认允许 Agent 自动创建分支或提交/推送；Bot 的任务工作区策略必须服从用户明确的 Git 策略。本项目仓库当前只保留 main 与 testing，任何本项目开发操作不得自行创建其他分支。
- 不把网络可达、RPC 登录或 ACP 连接当作工具授权；所有动作仍由 Bot Policy/Approval 在执行端复核。

### 11.2 ARCO：逐步骤 Rubric 与进化评估

参考：
- [ARCO 论文](https://arxiv.org/abs/2606.21262)。
- [ARCO 研究代码](https://github.com/zihangtian/ARCO)。

ARCO（Adaptive Rubric CO-evolution）提出由共享骨干的 Rubric 模型为每个动作生成 K=3 条自然语言标准，并输出 Rubric 条件化步骤奖励；轨迹分解约束使步骤奖励总和与二元结果奖励相联系，Rubric 模型与策略在同一 on-policy rollout 上共同优化。论文报告 HotpotQA、2WikiMultiHopQA、MuSiQue 等多跳问答基准及两种开源模型。

源码级核验发现，公开仓库只有 7 次提交，提供的是 HotpotQA + Qwen3-4B-Instruct-2507 的最小训练实现：GPT 教师轨迹预热、策略 π 与 Rubric 模型 μ 的 SFT、再进入共同演进 RL；默认使用 LoRA/bf16、vLLM、SimCSE 检索器，配置采用 2,000 条训练样本和 500 条评估样本，README 说明单张 80GB GPU 可运行 Qwen3-4B 设置。requirements.txt 固定了 torch 2.6.0、transformers 4.46.3、vllm 0.6.4.post1 等研究环境依赖。该仓库根目录未发现 LICENSE 文件（GitHub 内容接口对 LICENSE 返回 404），因此不能据此假定源码可再分发或可复制；只参考论文方法与公开说明，未经作者许可不复制代码或训练数据。其特定数据、模型、硬件和训练管线不能直接外推为通用 Bot 进化架构。

可借鉴机制：
- 把任务拆成可核验步骤，对每一步定义与当时上下文相关的评价标准，而非只给整个任务一个总分。
- 对每一步记录目标、前置条件、预期证据、实际结果、失败类别和评价理由。
- 评价标准应能随失败模式变化而更新，但必须版本化，并保留旧版本以便重算和对照。
- 将步骤级评价与最终任务结果、真实 Artifact、用户审查相互校验，形成可解释的错误归因。

Bot 的安全化落地：
- PRD-09 V1 先采用规则评估器、结构化 Rubric、离线回放和人工复核；动态 Rubric 只能生成候选评价标准。
- 维护固定的锚定评估集、已知反例、人工标注样本和策略版本，监测评价标准漂移、奖励投机及评分器退化。
- 不允许 Agent 只凭自评或自生成 Rubric 证明自己成功；评分必须关联原始事件、工具回执、Artifact 和外部可验证证据。
- 评估器与策略的变化分开记录；候选 Rubric 先影子评估/离线比较，通过阈值和人工批准后才可发布。
- 不把论文中的强化学习、梯度训练、模型参数共同训练和高算力实验作为 Bot V1 前置依赖；未来若研究训练，必须单独建立数据授权、隔离实验、基线和回滚机制。

### 11.3 Arco Design：企业级 UI 设计系统

参考：
- [Arco Design 官方组织](https://github.com/arco-design)。
- [React 组件库](https://github.com/arco-design/arco-design)。
- [Vue 组件库](https://github.com/arco-design/arco-design-vue)。
- [官方资源索引](https://github.com/arco-design/awesome-arco)。
- [React 最新发布记录](https://github.com/arco-design/arco-design/releases)。
- [Vue 最新发布记录](https://github.com/arco-design/arco-design-vue/releases)。
- [Arco Design Mobile](https://github.com/arco-design/arco-design-mobile)。

Arco Design 提供 React、Vue 与移动 H5/WebView 组件体系、可定制主题和设计资源；React、Vue 与 Mobile 官方仓库均标注 MIT。以 2026-12-08 可见的 GitHub Releases 为准，React 最新发布标签为 2.66.17，Vue 最新发布标签为 2.59.0；但 React 仓库 main 分支 package.json 显示 2.66.16，说明“main 分支版本”与“最新发布标签”可能不同，Bot 不能仅凭 main 分支推断依赖版本，正式采用必须锁定具体发布标签/包版本并复核其依赖树。Mobile 库定位为移动 H5/WebView，提供 50+ 组件、按需引入、主题配置和 SSR 能力，不等于原生 Android/iOS 组件库。

可借鉴的是设计系统治理方式：统一 Design Tokens、语义组件、全局/组件级主题配置、按需加载、组件文档与示例，以及桌面/移动不同交互密度的适配。公开 README 和主题文档可以证明其具备主题定制能力，但不能替代 Bot 对键盘导航、屏幕阅读器、对比度、焦点管理、触控目标和 reduced-motion 的独立无障碍审计。

对 Bot 的采用：
- PRD-07 建立 Bot 自己的设计 Token 与语义化组件层，统一颜色、间距、字体、状态、层级、圆角和动效；避免各页面硬编码视觉值。
- 将常用 UI 组件、任务状态组件、审批组件、Artifact/Diff 视图和空/错误/加载状态沉淀为可复用组件。
- 桌面端技术选型仍通过 PRD-07.1 Spike 决定；Arco React/Vue 是候选比较对象，不在本轮直接确定框架或增加依赖。
- 采用前须复核目标版本、许可证、浏览器/Electron/目标平台支持、维护活跃度、依赖和无障碍质量；版本选择以正式发布标签和锁文件为准，不使用浮动 main。
- Mobile 组件只作为 H5/WebView 候选；若桌面产品需要原生移动端，必须另行评估原生 UI 技术栈，不能把 Mobile React 组件库当成原生控件。

### 11.4 Kosmos Arco：受约束的生成式 UI

参考：
- [What is Arco](https://docs.kosmos.computer/guide/what-is-arco)。
- [Generative Blocks](https://docs.kosmos.computer/guide/generative-blocks)。
- [Block Registry](https://docs.kosmos.computer/reference/block-registry)。
- [Standards Map](https://docs.kosmos.computer/reference/standards-map)。
- [Kosmos Arco 当前生成式 UI 渲染与目标 Registry 的状态说明](https://docs.kosmos.computer/guide/generative-blocks)。

这里的 Arco 是 Kosmos 的生成式 UI 库，不是 Arco Design。必须区分“当前实现”和“目标设计”：官方文档说明当前 Chat/生成应用渲染主要通过 OpenUI Lang（`@openuidev/lang-core`、`@openuidev/react-lang`、`@openuidev/react-ui`）；统一 `defineBlock()` / Block Registry 则仍明确标记为 planned。目标设计把 Shell/工作区与 UI 组件词汇分离，Agent 只能从有类型、有 Schema 的组件/区块集合中组合界面；Registry Manifest 描述稳定类型、参数 Schema、用途、适配规则、Golden Examples 和渲染器，再由同一来源生成运行时校验、JSON Schema、提示词词汇、文档与渲染映射。因此 Bot 只能借鉴其目标契约与治理思路，不能把 planned Registry 描述成现成稳定产品，也不能把 OpenUI Lang 的当前渲染能力误认为 Registry 已经落地。

对 Bot 的采用：
- PRD-07 可规划受约束的 UI Block Registry：组件类型白名单、版本化 Schema、运行时校验、渲染器映射、尺寸/输入适配和 Golden Examples。
- Agent 输出结构化 UI 描述，不直接输出可执行 HTML/JS/CSS；未知组件、越权绑定、非法参数和不允许的动作必须拒绝或降级为安全文本。
- UI 数据绑定只能访问经 Application API 授权的只读数据或显式动作；界面声明不能绕过 Policy/Approval。
- 将即时会话块与可持久化的用户应用/工作区分开管理，持久化内容需有版本、来源和权限。
- 先交付静态组件和受控数据卡片；动态生成应用作为后续独立能力，不进入 V1 关键路径。

### 11.5 统一采用矩阵

| 参考 | 决策级别 | 纳入 Bot 的设计 | 主要阶段 | 不直接采用 |
| --- | --- | --- | --- | --- |
| T3 Code 核心架构 | **采纳原则，Bot 自有实现** | 服务端执行权、类型化客户端契约、事务 Outbox、幂等回执、租约/恢复、工作区/检查点、远程身份和多端同步 | PRD-00/03/04/04.5/06/07/08 | T3 Runtime、Effect/TS 技术栈、默认自动 Git 操作；不得照搬线程级取消语义 |
| ACP（T3 接入方式） | **有条件采纳，V1 不接入** | 可选 Agent Runtime Adapter、协议版本协商、能力声明、参数数组与权限边界 | PRD-02 后续 ADR | 把 ACP 当模型 Provider 协议；在当前阶段引入第二条 Agent 主路径 |
| ARCO | **采纳评价思想，不采纳训练管线** | 步骤级 Rubric、可解释诊断、锚定集、版本化评估器与离线对照 | PRD-06/09 | V1 强化学习训练、无人监督自我评分；未获许可复制研究代码/数据 |
| Arco Design | **采纳设计系统原则，组件包有条件选型** | Token、组件规范、主题、可复用 UI、响应式/触控适配 | PRD-07 | 未经 Spike 就锁定 React/Vue 或依赖版本；将 H5 Mobile 库误作原生 UI |
| Kosmos Arco | **仅采纳目标架构，后续验证** | Schema 驱动 Block Registry、运行时校验、适配与安全渲染 | PRD-07 后续 | 任意代码生成、把 planned Registry 当成已交付能力或直接依赖未成熟实现 |

### 11.6 采用门槛与后续验证

1. 参考不等于依赖；先提炼契约和验收标准，再决定是否引入源码/包。
2. 任何代码复用前核验精确 commit、LICENSE、NOTICE、传递依赖、漏洞、维护状态和文件级版权。
3. 新协议必须通过 Bot 自有 Adapter/Bridge，不能把第三方内部类型泄漏到领域层。
4. 新 UI Block 必须有 Schema、权限声明、渲染测试、适配规则和安全失败行为。
5. 评价器升级必须有锚定集、反例、评分漂移监控、人工审查和回滚。
6. 本轮不改变 PRD-02.1、PRD-03 至 PRD-10 的实现状态；相关内容均为计划和后续 Spike/ADR 要求。
