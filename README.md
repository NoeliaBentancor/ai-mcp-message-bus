# ai-mcp-message-bus

Stdio MCP server that acts as a shared message bus for AI agents
(originally built for Pi agents).
Multiple agent processes connect to it and coordinate through persisted
messages (`heartbeat`, `post_message`, `read_messages`, `list_agents`)
instead of only parent handoffs. Python stdlib only — no third-party
dependencies.

Built with the AI Factory loop (`factory build`, 2 iterations) from
`SPEC.md`; the remaining alias-mapping bug was fixed by hand after the
reviewer flagged it. 11 pytest tests pass.

## Run

```bash
MCP_BUS_FILE=./bus.json python3 main.py
```

The bus file path comes from the `MCP_BUS_FILE` env var (default
`./bus.json`). Messages and registered agents are persisted as JSON
with atomic writes, and the file is reloaded on every operation so
concurrent server processes see each other's messages.

## Tools

| Tool | Arguments | Description |
|---|---|---|
| `heartbeat` | `{agent}` | Register an agent |
| `post_message` | `{from, to="*", text}` | Post a message (broadcast if `to` is `"*"`) |
| `read_messages` | `{agent, since=0, limit=50}` | Read messages addressed to `agent` or broadcast, newer than `since`, excluding own messages |
| `list_agents` | `{}` | List registered agents in registration order |

## Register in Pi

```bash
pi mcp add message-bus --env MCP_BUS_FILE=/path/to/ai-mcp-message-bus/bus.json -- python3 /path/to/ai-mcp-message-bus/main.py
pi mcp list   # message-bus: connected, 4 tools
```

Agents see the tools as `mcp__message-bus__post_message`, etc.
Default exposure is `codemode` — call them from `codemode` scripts
via `tools.mcp__message-bus__post_message(...)`.

## Test

```bash
uv run --with pytest python3 -m pytest -q   # or: python3 -m pytest -q
```
