# PR-01：初始化可插拔多 Provider AI Bot 骨架（含审查闸门与多代理分发规划）

## 1. PR 标题（候选）

- `feat: initialize multi-provider AI bot skeleton with MCP tooling`
- `feat: bootstrap pydantic-ai agent scaffold, provider config, and review-gated task flow`

## 2. 动机与目标

构建一个可接入市面 AI API Key 的 Bot，并在其上支持「草案 AI → 用户审查确认 → 分发子代理 / 群聊」的协作流水线。

本 PR（PR-01）只交付项目根基：目录结构、配置模型、依赖锁定、MCP 自检链路与文档。对话能力、Provider 注册表、审查闸门、子代理分发按后续 PR 渐进落地。

## 3. 当前交付范围（本 PR 包含）

### 3.1 文件清单

| 文件 | 用途 |
| --- | --- |
| `docs/README.md` | 环境说明、框架选型、MCP 自检方式、下一步清单 |
| `.env.example` | 环境变量模板；真实 `.env` 不进入版本库 |
| `.gitignore` | 排除 `.env`、`.venv`、`node_modules`、`dist`、`__pycache__`、sourcemap |
| `python/src/config.py` | pydantic-settings 配置模型，读取 OpenAI / Anthropic 环境变量 |
| `python/src/hello_agent.py` | 最小客户端骨架；Key 为空时不构造客户端 |
| `python/src/mcp_server_demo.py` | FastMCP 示例服务（`add`、`multiply` 两个工具） |
| `python/src/agent_mcp_check.py` | in-process MCPToolset 链路自检，校验工具清单可读取 |
| `python/requirements-lock.txt` | Python 依赖锁定清单（venv freeze） |
| `node/src/index.ts` | Node/TS 启动骨架；读取运行环境与 Key 状态 |
| `node/package.json` / `package-lock.json` / `tsconfig.json` | Node 工程依赖、锁文件、编译配置（输出至 `dist/`） |
| `python/.env` / `node/.env` | 本地环境文件；密钥与模型字段留空，不提交、不写入明文 |

### 3.2 已验证版本（venv / Node 实测）

| 组件 | 版本 |
| --- | --- |
| Python | 3.12.11 |
| Node | v22.23.4；npm 10.9.9 |
| pydantic-ai | 2.77.0 |
| CrewAI | 1.15.47 |
| LangChain | 1.5.2（当前选型未采用其 MCP 路径） |
| openai | 2.54.0 |
| anthropic | 2.16.0 |
| mcp | 2.3.0 |
| fastmcp | 4.2.7 |

### 3.3 自检状态

- Python MCP 链路自检通过：本地 FastMCP 服务经 MCPToolset 接入，工具清单 `add`、`multiply` 可读取；未调用真实模型。
- Node `build`（tsc）输出到 `dist/`，源码目录只保留 `index.ts`。
- 锁定清单与 venv 已装包比对一致；源码无硬编码密钥；`.env` 密钥字段为空。
- 真实模型工具调用测试待 API Key 填入后进行；Key 由用户本人申请与填写，助手不代写、不读取明文。

## 4. 架构决策

### 4.1 框架选型

- 起步采用 **pydantic-ai 2.77.0**：原生 `MCPToolset`，单 Agent + 本地工具链路最轻。
- 多角色流水线需求明确后再评估 **CrewAI 1.15.47**。
- LangChain `langchain.mcp` 当前缺少 client extra，导入报错；不影响 pydantic-ai 路线。

### 4.2 目标分层（后续 PR 实现）

1. **Provider 适配层**：`ProviderProfile`、协议适配器与模型元数据；分层、实体和能力口径见 PR-00 第 4、5、6 节。
2. **Bot 对话层**：会话历史、对话方法、超时与空 Key 兜底。
3. **工具层**：现有 MCP 链路作为外部工具挂载通道。
4. **审查闸门、分发层、群聊模块、汇聚层**：状态边界、Worker 口径和群聊定义见 PR-00；本 PR 不实现这些模块。

### 4.2.1 已锁定选型

| 决策点 | 口径 |
| --- | --- |
| 首轮语言 | 仅 Python；Node 对等实现延后到 PR-7 |
| 架构口径 | Provider、审查闸门、Worker、群聊、本地存储与应用壳分层见 PR-00 |
| 模型能力 | `tool_use`、`image_in`、`reasoning`；`reasoning` 归一厂商 thinking/effort，界面显示具体档位名称 |
| Bot 形态 | Bot 内核与本地桌面应用壳分层；窗口框架延后选择；CLI 非默认交付入口 |
| Worker 口径 | 同进程、串行、隔离；先串后并、先隔后通；细节见 PR-00 6.4 |
| 进程隔离 / 远程分发 | 各自独立后续切片；不并入首轮 PR-4 |

### 4.3 后续 PR 切片

| PR | 内容 | 复用现有 |
| --- | --- | --- |
| PR-1 | 骨架入库：目录、忽略规则、配置模型、依赖锁定、文档、MCP 自检 | 本 PR |
| PR-2 | Provider 注册表 + 协议抽象 + 客户端工厂 + 模型目录归一化 | 复用 `config.py` 结构与客户端空值兜底 |
| PR-2b | 本地加密配置、Key 存储与远程响应缓存 | 依赖 PR-1，供 PR-2 使用 |
| PR-3 | 任务包模型 + 状态机 + 人工审查闸门（JSON/Markdown 产物、批准/驳回） | 复用 pydantic 模型惯例 |
| PR-4 | 层级子代理分发（同进程、串行、隔离）：Dispatcher、Worker 指派回收与结果接口 | 复用 MCP 服务与自检模式 |
| PR-4.5（独立切片） | Worker 进程隔离（stdio 子进程）；接口不变，仅替换执行后端 | 复用 PR-4 Worker 抽象 |
| PR-5 | 群聊模块（Bot 功能之一）：消息广播、认领、会话日志，开放 Worker 互通；并发派发在此阶段评估 | 依赖 PR-4.5 |
| PR-6 | 结果汇聚与验收报告 | 复用模型校验惯例 |
| PR-6.5 | 本地应用壳：设置、审查、状态与结果视图；框架在切片前定稿 | 依赖 PR-3 状态接口与 PR-4 结果接口 |
| PR-7（可选） | Node 对等实现：补齐 baseURL 读取与客户端 | 复用 Node 编译配置 |
| PR-8（独立切片） | 远程 Worker 分发：MCP Streamable HTTP / A2A 交接、鉴权、断线与重试 | 复用 Worker 接口契约 |

## 5. 参考项目与许可证处理

参考仓库清单、许可证结论和代码借用边界统一见 PR-00 第 9 节；本骨架不拷贝第三方源码。

## 6. 接口配置参考

OpenAI 兼容端点（DeepSeek；日常填入本地加密配置，`.env` 仅高级用户兜底）：

- `OPENAI_BASE_URL=https://api.deepseek.com`
- `OPENAI_API_KEY=`（用户本人在平台申请）
- `OPENAI_MODEL=deepseek-flash`；复杂推理可选 `deepseek-v4-pro`
- Anthropic 兼容地址：`https://api.deepseek.com/anthropic`
- 来源：<https://api-docs.deepseek.com/zh-cn/>

## 7. 不在本 PR 范围

网关转发、Key 池、限流熔断、负载均衡、语义缓存、虚拟 Key、流式脱敏、Web 管理台、Docker/Helm 部署；真实模型连通测试；群聊模块；结果汇聚报告。

## 8. 决策记录（已确认）

1. 产品定位、Provider、模型目录、额度、Worker、存储、订阅、仓库与许可证策略统一见 PR-00 第 6、7、9 节。
2. 本骨架首轮仅 Python；Node 对等实现延后到 PR-7。
3. 核心对话层与传输解耦；CLI 仅留给高级用户自行安装配置，不是默认交付入口。
4. MCP 示例链路只验证工具清单读取，不调用真实模型。

## 9. 后续开放议题（不阻塞 PR-1 / PR-2）

- 并发派发的结果回收顺序与上下文隔离方案。
- 远程 Worker 的鉴权、超时、断线恢复与结果一致性。
- Anthropic 适配器的消息格式与工具调用翻译。
- 公开仓切出时的依赖许可证审计与 LICENSE 选择。

## 10. 审查清单（合并前逐项核对）

- [ ] 事实可核验：版本、接口地址、参考仓库许可证均有来源，未编造链接与数据。
- [ ] 代码自检：Python MCP 链路通过；Node 编译产物归属 `dist/`；依赖锁定与安装一致。
- [ ] 只留成品：无 `__pycache__`、构建中间产物、临时抓取文件入库。
- [ ] 改动归属：源码、配置、文档分层清晰；第三方思路未混入未标注代码。
- [ ] 目标进展：环境骨架、框架选型、审查决策、仓库策略已记入长期目标。
- [ ] 凭证安全：无硬编码 Key；`.env` 不提交；明文凭证不进入日志与提交信息。
