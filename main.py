"""MCP message bus server: stdio JSON-RPC 2.0, stdlib only.

Tools (see SPEC.md): heartbeat, post_message, read_messages, list_agents.
The bus file is MCP_BUS_FILE (default ./bus.json); see store.py.
"""

import json
import os
import sys

from store import MessageStore

_stores = {}


def _get_store():
    path = os.environ.get("MCP_BUS_FILE") or "bus.json"
    if path not in _stores:
        _stores[path] = MessageStore(path)
    return _stores[path]


def _reset_store_cache():
    _stores.clear()


TOOLS = [
    {
        "name": "heartbeat",
        "description": "Register or heartbeat an agent",
        "inputSchema": {
            "type": "object",
            "properties": {"agent": {"type": "string"}},
            "required": ["agent"],
        },
    },
    {
        "name": "post_message",
        "description": "Post a message from one agent to another (to='*' broadcasts)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "from": {"type": "string"},
                "to": {"type": "string"},
                "text": {"type": "string"},
            },
            "required": ["from", "text"],
        },
    },
    {
        "name": "read_messages",
        "description": "Read messages addressed to an agent (or broadcast), newer than since",
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent": {"type": "string"},
                "since": {"type": "integer"},
                "limit": {"type": "integer"},
            },
            "required": ["agent"],
        },
    },
    {
        "name": "list_agents",
        "description": "List registered agents",
        "inputSchema": {"type": "object", "properties": {}, "required": []},
    },
]


def _require_str(arguments, field):
    value = arguments.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"'{field}' is required and must be a non-empty string")
    return value


def _dispatch_tool(name, arguments):
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be an object")
    store = _get_store()
    if name == "heartbeat":
        agent = _require_str(arguments, "agent")
        store.heartbeat(agent)
        return {"ok": True, "agent": agent}
    if name == "post_message":
        sender = _require_str(arguments, "from")
        text = arguments.get("text")
        if not isinstance(text, str):
            raise ValueError("'text' is required and must be a string")
        to = arguments.get("to", "*")
        if not isinstance(to, str) or not to.strip():
            raise ValueError("'to' must be a non-empty string")
        return store.post_message(sender, to, text)
    if name == "read_messages":
        agent = _require_str(arguments, "agent")
        since = arguments.get("since", 0)
        limit = arguments.get("limit", 50)
        if not isinstance(since, int) or isinstance(since, bool) or since < 0:
            raise ValueError("'since' must be a non-negative integer")
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("'limit' must be a positive integer")
        messages = store.read_messages(agent, since=since, limit=limit)
        return {"messages": messages, "next_since": messages[-1]["id"] if messages else since}
    if name == "list_agents":
        return {"agents": store.list_agents()}
    raise ValueError(f"Unknown tool: {name}")


def _error_result(req_id, message):
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "result": {
            "content": [{"type": "text", "text": json.dumps({"error": str(message)})}],
            "isError": True,
        },
    }


def handle_request(request):
    if isinstance(request, (str, bytes)):
        try:
            request = json.loads(request)
        except Exception:
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
    if not isinstance(request, dict):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
    method = request.get("method")
    req_id = request.get("id")
    if isinstance(method, str) and method.startswith("notifications/"):
        return None
    if method is None:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32600, "message": "Invalid Request"}}
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "mcp-message-bus", "version": "0.1.0"},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = request.get("params")
        if not isinstance(params, dict):
            return _error_result(req_id, "Invalid params")
        name = params.get("name")
        if not isinstance(name, str) or not name:
            return _error_result(req_id, "name is required")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            return _error_result(req_id, "arguments must be an object")
        try:
            data = _dispatch_tool(name, arguments)
        except Exception as exc:
            return _error_result(req_id, str(exc) or exc.__class__.__name__)
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"content": [{"type": "text", "text": json.dumps(data)}], "isError": False},
        }
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": "Method not found"}}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except Exception:
            print(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}), flush=True)
            continue
        response = handle_request(request)
        if response is not None:
            print(json.dumps(response), flush=True)


if __name__ == "__main__":
    main()
