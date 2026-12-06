# AI Bot 开发环境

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

## MCP 工具链路（已自检，未调真实模型）

- `python/src/mcp_server_demo.py` — 本地 FastMCP 示例服务（`add`、`multiply`）。
- `python/src/agent_mcp_check.py` — in-process 客户端封装 MCPToolset，读取工具清单验证链路。
- `python/src/models.py`、`paths.py`、`secure_store.py`、`credential_backend.py`、`config_repo.py` — PR-2b 本地 Profile、模型元数据、Fernet Key 与请求头加密、凭据后端抽象和远程响应缓存；`config_store_check.py` 验证本地落盘与加解密往返。

## 下一步

1. PR-2：Provider 注册表、协议抽象、客户端工厂与模型目录归一化。
2. 用真实模型跑一次带工具调用的 Agent 请求；Key 由用户本人填入。
3. 把示例工具替换为实际业务 MCP 服务（stdio 子进程或 HTTP）。
