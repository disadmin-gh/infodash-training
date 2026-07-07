# InfoDash AI Search MCP

## Overview
Custom MCP server exposing Azure AI Search operations as tools.

## Skills Library
- `azure_search_skill.py` - Data source, index, indexer creation
- `azure_storage_skill.py` - Storage account, blob management

## MCP Tools
- `create_data_source(env)` - Register Blob data source
- `create_index_schema(env)` - Create search index with vector config
- `create_indexer(env)` - Link data source → index with skillset

## How to Use
1. Start MCP server: `python mcp_server.py`
2. Claude Code calls tools via MCP protocol
3. Tools delegate to skill functions

## Architecture
Claude Code → MCP Server → Skills Library → Azure SDKs

## Environment & Requirements

- **OS**: Windows 11
- **Shell**: PowerShell (NOT bash)
- **Python**: 3.13, venv at /venv/
- **All scripts and commands must be PowerShell syntax**
- **All imports use Python Azure SDKs** (not Azure CLI)

## Code Standards
- Python only (no bash, no PowerShell scripts for logic)
- Error handling for all Azure SDK calls
- Use DefaultAzureCredential for auth
- Load config from .env via python-dotenv