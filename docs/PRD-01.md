# PRD-01：Python-only 项目骨架交付记录

> **状态：** 已完成。  
> **文档性质：** 记录 PRD-01 实际交付内容与验证结果，不作为后续功能的实现计划。  
> **产品需求：** [项目总 PRD](PRD.md)。  
> **架构边界：** [PRD-00](PRD-00.md)。  
> **后续阶段：** [PRD-02 Provider 计划](PRD-02.md)。

## 1. 阶段目标

建立 Bot 的 Python 工程基础，使后续 Provider、Agent、MCP 工具和任务协作功能能够在可重复的开发环境中逐步实现。

PRD-01 只负责项目骨架、基础配置、依赖锁定、MCP 示例链路和项目文档。它不交付多 Provider 注册表、正式加密配置、人工审查闸门、Worker 或桌面应用。

## 2. 实际交付范围

| 文件/目录 | 交付用途 |
| --- | --- |
| `docs/README.md` | 开发环境、项目文档索引、框架选型和自检入口 |
| `.env.example` | 高级用户命令行兜底配置模板 |
| `.gitignore` | 排除真实环境变量、虚拟环境、构建产物和缓存 |
| `python/src/config.py` | 临时单组环境配置读取 |
| `python/src/hello_agent.py` | 临时客户端自检骨架；空 Key 时不构造客户端 |
| `python/src/mcp_server_demo.py` | FastMCP 示例服务，提供 `add`、`multiply` 工具 |
| `python/src/agent_mcp_check.py` | in-process MCPToolset 链路自检 |
| `python/requirements-lock.txt` | Python 环境依赖锁定清单 |

真实 `.env` 和密钥不属于交付文件；本地文件必须被忽略，不得提交。

## 3. 已记录的开发环境基线

以下版本是 PRD-01 交付时记录的实测基线，不代表它们永远是最新版本，也不构成后续必须升级或永久固定的产品要求。

| 组件 | PRD-01 记录版本 |
| --- | --- |
| Python | 3.12.11 |
| pydantic-ai | 2.77.0 |
| CrewAI | 1.15.47 |
| LangChain | 1.5.2 |
| openai | 2.54.0 |
| anthropic | 2.16.0 |
| mcp | 2.3.0 |
| fastmcp | 4.2.7 |

依赖更新应结合兼容性、许可证、维护状态和自动化测试单独审查，不应只因存在新版本就盲目升级。

## 4. 框架与工程决策

- 首轮语言仅 Python；Node/TypeScript 对等实现延后至可选 PRD-07。
- 起步采用 pydantic-ai，利用其 MCPToolset 支持单 Agent 与本地工具链路。
- CrewAI 是多角色流程需要明确后再评估的备选，不是当前强制运行时依赖。
- LangChain 的 MCP 路径在 PRD-01 环境中遇到 client extra 导入问题，因此没有作为当前 MCP 主路径。
- Bot 内核与未来本地桌面应用壳分层；GUI 框架延后决定。
- CLI 仅作为高级用户自检/兜底方式，不是 V1 默认交付界面。

## 5. PRD-01 验证记录

已记录并完成的检查：

- [x] 本地 FastMCP 示例服务可被 MCPToolset 接入。
- [x] 可读取 `add`、`multiply` 两个工具的工具清单。
- [x] 该自检不依赖真实模型调用。
- [x] 依赖锁定清单与当时虚拟环境安装结果比对一致。
- [x] 源码未发现硬编码 API Key。
- [x] 真实 `.env` 不纳入版本库，示例密钥字段为空。
- [x] PRD-01 未保留 Node/TS 骨架。

**验证边界：** MCP 工具清单可读取，不等于真实模型工具调用已验证；真实模型连通性需要用户自行配置有效凭据后另行测试。PRD-01 验证也不代表后续 Provider、存储、任务审查或 Worker 功能已完成。

## 6. 与后续阶段的边界

| 后续阶段 | 交付内容 | 与 PRD-01 的关系 |
| --- | --- | --- |
| PRD-02 | Provider Profile、协议、Adapter、Registry、Factory、模型目录与能力解析；本地加密 Profile、Key/Header 存储、凭据后端和缓存 | 替换临时单组客户端配置；本地凭据存储为实验性边界，需随 PRD-02 专项验收 |
| PRD-03 | TaskPackage、状态机、人工批准/驳回 | 不属于 PRD-01 |
| PRD-04 | 同进程串行 Worker 分发 | 不属于 PRD-01 |
| PRD-04.5 | Worker 进程隔离 | 不属于 PRD-01 |
| PRD-05 | 内部群聊模块 | 不属于 PRD-01 |
| PRD-06 | 结果汇聚与验收报告 | 不属于 PRD-01 |
| PRD-07 | 本地桌面应用与升级迁移 | 不属于 PRD-01 |
| PRD-08 | 远程 Worker 分发 | 不属于 PRD-01 |
| Node/TypeScript 对等实现 | 可选跨语言扩展，不占主阶段编号 | 不属于 PRD-01 |

PRD-01 的临时 `config.py` 和 `hello_agent.py` 不应被误认为最终 Provider 架构。后续迁移应保留必要的自检能力，并以 PRD-02 的统一接口为准。

## 7. PRD-01 验收结论

PRD-01 的目标限定为 Python 项目骨架和 MCP 自检链路。根据本阶段已记录的交付与验证结果，PRD-01 标记为**已完成**。

以下事项不由 PRD-01 验收覆盖：

- 真实 Provider API 的完整兼容性。
- 多 Profile 管理与本地加密凭据的正式验收。
- 真实模型的工具调用与流式行为。
- 任务审查、Worker、群聊、结果汇聚和桌面应用。
- 生产级打包、跨操作系统安装和升级。

## 8. 维护规则

PRD-01 文档以历史交付事实为主。若后续源码发生变化，应在对应阶段文档记录新实现，不应静默改写本阶段的历史验证结论。当前项目状态以 [项目阶段索引](PRD.md) 为准。
