# Bot — 本地多 Provider AI Agent

当前仓库处于 Python 内核开发阶段。`main` 保持稳定主线，`testing` 专用于验证；测试分支已完成 PRD-02.2 不可变 Adapter Registry，并按 ADR-001 选定 PydanticAI 原生 OpenAI-compatible Provider 作为唯一 Agent 模型执行路径。CI #468/#478/#517 已通过 ModelRoute/ModelRouter/ResolvedModel/ProviderRuntime、AgentRuntime/AgentSession 与 BotApplication 组合入口的首轮验证；CI #509 通过共享 Client 关闭失败后的资源保留与重试清理。CLI/Worker/服务入口接线、持久化 Gateway 目标、真实业务工具、结构化输出、多轮历史和完整生产生命周期压力回归仍未完成，PRD-02 整体尚未验收。任务审查闸门、Worker 分发、内部协作、结果汇聚和桌面应用尚未实现。

## 文档入口

- [项目总 PRD](docs/PRD.md) — 产品目标、阶段索引、验收门槛和非目标
- [PRD-00 产品基础与架构边界](docs/PRD-00.md)
- [PRD-01 Python 骨架交付记录](docs/PRD-01.md)
- [PRD-02 Provider 接入与本地凭据存储](docs/PRD-02.md)
- [ADR-001：PydanticAI 原生 Provider 主路径](docs/ADR-001-pydanticai-native-provider.md)
- [PRD-03 任务与人工审查](docs/PRD-03.md)
- [PRD-04 Worker 执行](docs/PRD-04.md)
- [PRD-04.5 Worker 进程隔离](docs/PRD-04.5.md)
- [PRD-05 内部协作消息](docs/PRD-05.md)
- [PRD-06 结果汇聚与证据](docs/PRD-06.md)
- [PRD-07 桌面应用](docs/PRD-07.md)
- [PRD-08 远程 Worker](docs/PRD-08.md)
- [PRD-09 底层自我迭代进化引擎](docs/PRD-09.md)
- [PRD-10 底层知识库引擎](docs/PRD-10.md)
- [开发结构与自检说明](docs/README.md)
- [开源项目调研与复用决策](docs/OPEN_SOURCE_RESEARCH.md) — GitHub/Gitee 类似项目、许可证初筛、阶段映射与复用准入规则
- [开源项目参考内容库](docs/OPEN_SOURCE_REFERENCE.md) — 已确认参考项目档案、横向对照与源码审查清单
- [界面参考原型](UI.html) — 本地 AI Bot 界面设计参考

## 环境要求

- Python 3.11 或更高版本；CI 当前使用 Python 3.11。
- Python 内置 `unittest` 执行测试；项目不使用 pytest。
- 所有命令默认在 `python/` 目录下运行。

## 1. 初始化虚拟环境

### Linux / macOS

```bash
cd python
python -m venv .venv
.venv/bin/pip install -r requirements-lock.txt
```

### Windows PowerShell

```powershell
cd python
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-lock.txt
```

后续命令中的 `.venv/bin/python`，在 Windows 上替换为 `.venv\Scripts\python.exe`。

## 2. 本地配置

复制示例文件：

```bash
cp .env.example python/.env
```

`python/.env` 是高级用户命令行兜底配置，不会提交到版本库。可填写：

- `OPENAI_BASE_URL`：OpenAI 兼容服务地址
- `OPENAI_API_KEY`：兼容接口密钥
- `OPENAI_MODEL`：默认模型 ID
- `ANTHROPIC_API_KEY`、`ANTHROPIC_MODEL`：Anthropic 兜底配置（可选）
- `APP_ENV`、`LOG_LEVEL`：运行环境与日志级别

多 Provider Profile、加密 Key/Header 和缓存属于 PRD-02 本地存储边界；当前实现为实验性状态，仍需独立专项验收。不要把真实 API Key、请求头、会话或缓存提交到 Git。

## 3. 运行自检与测试

先进入 `python/` 目录：

```bash
cd python
```

| 检查目的 | 命令 |
| --- | --- |
| 旧版 `.env` 配置读取自检（不创建 SDK 客户端、不发起请求） | `.venv/bin/python src/hello_agent.py` |
| MCP 示例工具链路清单自检 | `PYTHONPATH=src .venv/bin/python scripts/checks/agent_mcp_check.py` |
| 本地配置、加密存储和缓存边界自检 | `PYTHONPATH=src .venv/bin/python scripts/checks/config_store_check.py` |
| Provider 请求、响应和流事件契约自检 | `PYTHONPATH=src .venv/bin/python scripts/checks/provider_contract_check.py` |
| 单元测试 | `.venv/bin/python -m unittest discover -s tests -t . -v` |

MCP 自检只读取工具清单，不发起真实模型请求。真实模型连通性需要用户配置有效凭据后另行验证。

## 4. 当前实现边界

### 已存在

- Python 项目骨架与锁定依赖。
- 临时 `.env` 单组配置读取。
- FastMCP 示例服务与 `add`、`multiply` 工具清单读取链路。
- Provider Profile、凭据模型、请求/响应/流事件契约、异常类型和默认 OpenAI Chat 数据归一化。
- 本地 Fernet 加密文件、凭据后端抽象和远程缓存边界实验实现。

### 尚未实现

- 底层 Evolution Engine：经验记忆、诊断、改进提案、隔离实验、评估、策略版本发布与回滚已纳入 PRD-09 计划，尚无运行时代码。
- 底层 Knowledge Engine：知识源管理、文档导入解析、SQLite/FTS 检索、可选语义检索、权限过滤和引用构建已纳入 PRD-10 计划，尚无运行时代码。
- `testing` 已实现 Provider Registry、ModelRoute/ModelRouter/ResolvedModel、PydanticAI ProviderRuntime、AgentRuntime/AgentSession 与 BotApplication 组合入口；CI #468/#478/#517 已通过首轮固定路由、工具/流式调用、共享 Client 租约、兄弟会话取消隔离和优雅关闭测试；CI #509 已通过共享 Client 关闭失败后的资源保留与 Runtime 重试清理测试。CLI/Worker/服务启动接线、持久化 Gateway 目标、结构化输出、多轮历史、多 Client 并发关闭和生产高并发/故障注入验收仍未完成。Agent 唯一模型执行路径采用 PydanticAI 原生 Provider，不并行实现方案 B 自定义 Model/ModelClient 调用链。
- 模型目录获取、缓存、规范化和能力解析。
- TaskPackage、人工审查批准/驳回闸门。
- Worker 分发、内部群聊、结果汇聚和验收报告。
- 本地桌面应用壳与打包安装流程。

## 5. 安全注意事项

- `.env`、`.venv`、`__pycache__` 和缓存文件已由 `.gitignore` 排除。
- API Key 和自定义 Header 不得写入普通 Profile 明文、日志、测试快照或版本库。
- 本地 Fernet 密钥支持用户主动创建口令加密备份、在密钥缺失时验证现有密文后恢复，以及通过可恢复事务轮换密钥。轮换后旧备份不再匹配新密文，必须重新创建备份；备份必须另存到独立安全位置。
- 仓库内测试和自检不得使用真实生产密钥。

## 6. 开发推进

阶段划分、依赖顺序、开源复用许可证边界和验收要求以 [docs/PRD.md](docs/PRD.md) 为准。`testing` 当前推进 PRD-02.3-A：方案 A 已由 [ADR-001](docs/ADR-001-pydanticai-native-provider.md) 选定；ModelRouter/ResolvedModel/ProviderRuntime、AgentRuntime/AgentSession 与 BotApplication 组合入口已有首轮实现，CI #468/#478/#517 已通过，CI #509 已验证共享 Client 关闭失败后的资源保留与重试清理。下一步接入 CLI/Worker/服务入口，完成 Route/Gateway 持久化、真实业务工具、结构化输出、多轮历史与高并发/关闭故障注入回归。PRD-02.3-A 全部通过前不更新 `main`，PR-2 仍为草稿。PRD-09 Evolution Engine 与 PRD-10 Knowledge Engine 已完成架构计划，尚未实现运行时代码。
