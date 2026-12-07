"""本地示例 MCP 服务：计算器工具，供 pydantic-ai Agent 通过 in-process / stdio 接入。

启动（stdio，供外部 Agent 调用）：
    python src/mcp_server_demo.py
"""
from fastmcp import FastMCP

mcp = FastMCP("demo-tools")


@mcp.tool
def add(a: int, b: int) -> int:
    """返回两个整数之和。"""
    return a + b


@mcp.tool
def multiply(a: int, b: int) -> int:
    """返回两个整数之积。"""
    return a * b


if __name__ == "__main__":
    mcp.run()
