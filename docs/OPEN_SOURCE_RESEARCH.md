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
| BootAgent | [MaimoryLab/BootAgent](https://github.com/MaimoryLab/BootAgent) · Apache-2.0 | 桌面 Agent 管理、Provider 设置、环境检测、导入导出、任务中心、升级和发布包校验 | **PRD-06.5 产品/交付参考**；项目主要使用 Go/Wails，不复用其实现到 Python 内核 |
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
| Gitee — [a4agent](https://gitee.com/eogee/a4agent) | Gitee 页面显示多 Provider、MCP 和桌面任务管理；项目发布信息指向 GitHub 上游。 | PRD-02 Provider、PRD-06.5 桌面壳 | **B：镜像/上游对照**。不计为独立 Gitee 原创项目；以真实上游选定 commit 和许可证为准。 |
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
