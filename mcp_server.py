import asyncio
import contextlib
import sys

import mcp.types as types
from mcp.server import Server
from mcp.server.stdio import stdio_server

from setup_azure import load_env
from skills.azure_search_skill import create_data_source, create_index_schema, create_indexer

TOOLS = {
    "create_data_source": ("Register Blob data source", create_data_source),
    "create_index_schema": ("Create search index with vector config", create_index_schema),
    "create_indexer": ("Link data source → index with skillset", create_indexer),
}

ENV: dict = {}

server = Server("infodash-ai-search-mcp")


@server.list_tools()
async def list_tools() -> list[types.Tool]:
    return [
        types.Tool(name=name, description=description, inputSchema={"type": "object", "properties": {}})
        for name, (description, _func) in TOOLS.items()
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict | None) -> list[types.TextContent]:
    entry = TOOLS.get(name)
    if entry is None:
        return [types.TextContent(type="text", text=f"Unknown tool: {name}")]

    _description, func = entry
    try:
        with contextlib.redirect_stdout(sys.stderr):
            result = func(ENV)
        return [types.TextContent(type="text", text=f"{name} succeeded: '{result.name}' created/updated.")]
    except RuntimeError as e:
        return [types.TextContent(type="text", text=f"{name} failed: {e}")]
    except Exception as e:
        return [types.TextContent(type="text", text=f"{name} failed with unexpected error: {e}")]


async def main():
    global ENV
    with contextlib.redirect_stdout(sys.stderr):
        ENV = load_env()

    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
