import json
import subprocess
import sys

# Start MCP server as subprocess
server = subprocess.Popen(
    [sys.executable, "mcp_server.py"],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    bufsize=1,
)


def send(request):
    server.stdin.write(json.dumps(request) + "\n")
    server.stdin.flush()


def recv():
    return json.loads(server.stdout.readline())


# Handshake: initialize must complete before any other request is accepted
send(
    {
        "jsonrpc": "2.0",
        "id": 0,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": "test-mcp-client", "version": "0.1.0"},
        },
    }
)
recv()  # InitializeResult

send({"jsonrpc": "2.0", "method": "notifications/initialized"})

# Test 1: List tools
send({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
print("Tools available:")
print(json.dumps(recv(), indent=2))

# Test 2: Call list_container_blobs tool
send(
    {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {"name": "list_container_blobs", "arguments": {}},
    }
)
print("\nlist_container_blobs result:")
print(json.dumps(recv(), indent=2))

# Kill server
server.terminate()
