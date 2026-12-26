# mcp-message-bus

Stdio MCP server that acts as a shared message bus for Pi agents.
Multiple `pi` processes connect to it and coordinate through persisted
messages (`heartbeat`, `post_message`, `read_messages`, `list_agents`)
instead of only parent handoffs. Python stdlib only.

Built with the AI Factory loop (`factory build`, 2 iterations) from
`SPEC.md`; the remaining alias-mapping bug was fixed by hand after the
reviewer flagged it. 11 pytest tests pass.

## Run

```bash
MCP_BUS_FILE=~/mcp-message-bus/bus.json python3 main.py
```

## Register in Pi (already done)

```bash
pi mcp add message-bus --env MCP_BUS_FILE=/Users/noeliabentancor/mcp-message-bus/bus.json -- python3 /Users/noeliabentancor/mcp-message-bus/main.py
pi mcp list   # message-bus: connected, 4 tools
```

Agents see the tools as `mcp__message-bus__post_message`, etc.
Default exposure is `codemode` — call them from `codemode` scripts
via `tools.mcp__message-bus__post_message(...)`.
