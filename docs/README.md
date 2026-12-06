# AI Bot 开发环境

## 目录

- `python/` — Python Agent：虚拟环境 `.venv`、依赖清单 `requirements-lock.txt`、骨架 `src/`
- `.env.example` — 高级用户命令行兜底模板；日常配置以本地加密配置文件为准，真实 `.env` 不提交版本库

## 已安装（Python venv）

openai、anthropic、httpx、pydantic、pydantic-settings、pydantic-ai、mcp、fastapi、uvicorn、typer、rich、python-dotenv、jinja2、tenacity、aiohttp、websockets；框架备选：langchain、langchain-core、langchain-openai、crewai。

## 自检

Python：

```bash
cd python && . .venv/bin/activate && PYTHONPATH=src python src/hello_agent.py
```

MCP 工具链路：

```bash
cd python && . .venv/bin/activate && PYTHONPATH=src python src/agent_mcp_check.py
```

## 框架选型

采用 **pydantic-ai** 起步：原生 MCPToolset，支持 stdio / Streamable HTTP / SSE；单 Agent + 本地工具链路最轻。多角色流水线需求出现后再评估 CrewAI。

## MCP 工具链路（已自检，未调真实模型）

- `python/src/mcp_server_demo.py` — 本地 FastMCP 示例服务（`add`、`multiply`）。
- `python/src/agent_mcp_check.py` — in-process 客户端封装 MCPToolset，读取工具清单验证链路。

## 下一步

1. PR-2b：本地加密配置、Provider Profile 与 Key 存储；`.env` 仅作高级用户兜底。
2. 用真实模型跑一次带工具调用的 Agent 请求；Key 由用户本人填入。
3. 把示例工具替换为实际业务 MCP 服务（stdio 子进程或 HTTP）。
