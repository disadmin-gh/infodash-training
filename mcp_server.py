import asyncio
import contextlib
import sys

import mcp.types as types
from mcp.server import Server
from mcp.server.stdio import stdio_server

from setup_azure import load_env
from skills.azure_search_skill import create_data_source, create_index_schema, create_indexer, get_indexer_status, query_index
from skills.azure_storage_skill import list_container_blobs

EMPTY_SCHEMA = {"type": "object", "properties": {}}


def _format_created(result) -> str:
    return f"'{result.name}' created/updated."


def _format_blob_list(result) -> str:
    if not result:
        return "container is empty."
    return f"found {len(result)} blob(s): {', '.join(result)}"


def _format_query_results(result) -> str:
    if not result:
        return "no matches found."
    lines = [f"{i}. [{r['chunk_id']}] score={r['score']:.4f} {r['chunk'][:120]!r}" for i, r in enumerate(result, 1)]
    return f"{len(result)} match(es):\n" + "\n".join(lines)


def _format_indexer_status(result) -> str:
    parts = [f"status={result['indexer_status']}", f"last_run_status={result['last_run_status']}"]
    if result["item_count"] is not None:
        parts.append(f"items={result['item_count']}")
    if result["failed_item_count"]:
        parts.append(f"failed={result['failed_item_count']}")
    if result["errors"]:
        parts.append(f"errors={result['errors']}")
    return ", ".join(parts)


TOOLS = {
    "create_data_source": ("Register Blob data source", create_data_source, _format_created, EMPTY_SCHEMA),
    "create_index_schema": ("Create search index with vector config", create_index_schema, _format_created, EMPTY_SCHEMA),
    "create_indexer": ("Link data source → index with skillset", create_indexer, _format_created, EMPTY_SCHEMA),
    "list_container_blobs": ("List blobs in the storage container", list_container_blobs, _format_blob_list, EMPTY_SCHEMA),
    "query_index": (
        "Query the search index for matching chunks",
        query_index,
        _format_query_results,
        {
            "type": "object",
            "properties": {"query_text": {"type": "string", "description": "The search query text"}},
            "required": ["query_text"],
        },
    ),
    "get_indexer_status": (
        "Get indexer status (running, success, errors)",
        get_indexer_status,
        _format_indexer_status,
        EMPTY_SCHEMA,
    ),
}

ENV: dict = {}

server = Server("infodash-ai-search-mcp")


@server.list_tools()
async def list_tools() -> list[types.Tool]:
    return [
        types.Tool(name=name, description=description, inputSchema=input_schema)
        for name, (description, _func, _formatter, input_schema) in TOOLS.items()
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict | None) -> list[types.TextContent]:
    entry = TOOLS.get(name)
    if entry is None:
        return [types.TextContent(type="text", text=f"Unknown tool: {name}")]

    _description, func, formatter, _input_schema = entry
    try:
        with contextlib.redirect_stdout(sys.stderr):
            result = func(ENV, **(arguments or {}))
        return [types.TextContent(type="text", text=f"{name} succeeded: {formatter(result)}")]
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
