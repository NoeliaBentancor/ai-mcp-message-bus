# SPEC — mcp-message-bus

## Goal
A stdio MCP server that acts as a shared message bus for Pi agents.
Multiple agents (separate `pi` processes) connect to the same server
instance and coordinate through persisted messages instead of only
parent handoffs. Python stdlib only — no third-party dependencies.

## Design
- `main.py`: JSON-RPC 2.0 over stdio (newline-delimited JSON).
  Handles: `initialize`, `notifications/initialized` (no reply),
  `ping`, `tools/list`, `tools/call`, unknown method -> error -32601,
  malformed JSON -> error -32700.
- `store.py`: `MessageStore(path)` persisting JSON
  `{"messages": [...], "agents": [...]}` with atomic writes
  (temp file + `os.replace`). Each message:
  `{id, from, to, text, ts}`; ids increase monotonically from 1.
- Bus file path from `MCP_BUS_FILE` env var, default `./bus.json`.
- Tools (all via `tools/call`, result content is JSON text):
  - `heartbeat` `{agent}` -> registers agent, returns `{"ok": true, "agent": ...}`.
  - `post_message` `{from, to="*", text}` -> appends, returns the message.
  - `read_messages` `{agent, since=0, limit=50}` -> messages with
    `id > since`, addressed to `agent` or `"*"`, excluding messages
    sent by `agent` itself; returns `{"messages": [...], "next_since": <last id or since>}`.
  - `list_agents` `{}` -> `{"agents": [...]}` in registration order.
  - Invalid input (missing/empty required fields) -> tool result with
    `isError: true` and a clear message.
- `handle_request(request: dict) -> dict | None` pure-ish handler so
  tests can exercise the protocol without subprocesses. `main()`
  loops over stdin lines and prints responses.

## Acceptance criteria
- `python3 -m pytest -q` passes.
- Tests cover: store persistence + id monotonicity, post/read
  filtering (addressed vs broadcast vs own messages, `since`, `limit`),
  heartbeat/list_agents, initialize/tools/list, invalid input,
  unknown method, malformed JSON.
- Manual smoke: pipe `{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}`
  into `python3 main.py` and get a result with `serverInfo`.
