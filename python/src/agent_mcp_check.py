"""MCP 工具链路自检（不调用真实模型）：
在同一进程内把本地 FastMCP 服务包成 MCPToolset，列出 Agent 可见的 MCP 工具。
验证：服务注册 → 工具集封装 → 工具清单读取；不发起 LLM 请求。
"""
import asyncio

from pydantic_ai.mcp import MCPToolset
from fastmcp.client import Client

from mcp_server_demo import mcp


async def main() -> None:
    # in-process 客户端，避免网络与子进程；生产可换成 stdio 子进程。
    client = Client(mcp)
    toolset = MCPToolset(client)

    async with toolset:
        tools = await toolset.list_tools()
        names = [t.name for t in tools]
        print("MCP 工具已接入 Agent:", names)
        assert {"add", "multiply"} <= set(names), "示例工具缺失"

    print("链路自检通过：服务注册 → 工具集 → 工具清单读取正常。")


if __name__ == "__main__":
    asyncio.run(main())
