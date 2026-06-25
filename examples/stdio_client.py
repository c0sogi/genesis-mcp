#!/usr/bin/env python3
"""Example MCP client for the Genesis World stdio server."""

import asyncio
from pathlib import Path

from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


async def main() -> None:
    server = StdioServerParameters(command="uv", args=["run", "genesis-mcp"])

    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            print("Available tools:", [tool.name for tool in tools.tools])

            example_path = Path(__file__).with_name("genesis_example.py")
            code = example_path.read_text(encoding="utf-8")

            print("Running Genesis World simulation...")
            result = await session.call_tool(
                "run_simulation",
                arguments={
                    "code": code,
                    "parameters": {"backend": "cpu", "steps": 60, "show_viewer": False},
                    "timeout_seconds": 120,
                },
            )
            print("Simulation complete:")
            print(result)


if __name__ == "__main__":
    asyncio.run(main())
