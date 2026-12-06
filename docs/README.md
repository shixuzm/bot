# AI Bot 开发环境

## 项目文档

- [PR 路线图与状态总表](PR-ROADMAP.md) — PR 编号、依赖关系、开发顺序与当前进度的统一入口
- [PR-00 基础设定与架构边界](PR-00-foundation.md)
- [PR-01 Python 项目骨架](PR-01-project-skeleton.md)
- [PR-02 Provider 注册表与协议抽象计划](PR-02-provider-plan.md)

## 目录

- `python/` — Python Agent：虚拟环境 `.venv`、依赖清单 `requirements-lock.txt`、骨架 `src/`
- `.env.example` — 高级用户命令行兜底模板；日常配置以本地加密配置文件为准，真实 `.env` 不提交版本库

## 已安装（Python venv）

openai、anthropic、httpx、pydantic、pydantic-settings、pydantic-ai、mcp、fastapi、uvicorn、typer、rich、python-dotenv、jinja2、tenacity、aiohttp、websockets；框架备选：langchain、langchain-core、langchain-openai、crewai。

## 自检

Python：

```bash
cd python && .venv/bin/python src/hello_agent.py
```

MCP 工具链路：

```bash
cd python && .venv/bin/python src/agent_mcp_check.py
```

本地配置与加密 Key：

```bash
cd python && .venv/bin/python src/config_store_check.py
```

## 框架选型

采用 **pydantic-ai** 起步：原生 MCPToolset，支持 stdio / Streamable HTTP / SSE；单 Agent + 本地工具链路最轻。多角色流水线需求出现后再评估 CrewAI。

## MCP 工具链路与本地配置现状

- `python/src/mcp_server_demo.py` — 本地 FastMCP 示例服务（`add`、`multiply`）。
- `python/src/agent_mcp_check.py` — in-process 客户端封装 MCPToolset，读取工具清单验证链路。
- `python/src/models.py`、`paths.py`、`secure_store.py`、`credential_backend.py`、`config_repo.py` — 当前包含 PR-2b 相关实验性本地 Profile、模型元数据、Fernet Key 与请求头加密、凭据后端抽象和远程响应缓存；尚待独立正式验收。

## 开发入口

按 [PR 路线图](PR-ROADMAP.md) 的顺序推进。当前下一步为 PR-02.1；PR-02b 实验性实现不视为已验收。
