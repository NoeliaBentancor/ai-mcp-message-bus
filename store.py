"""JSON-backed message bus store with atomic persistence."""

import json
import os
import tempfile
import time


class MessageStore:
    """Persist messages and agent heartbeats to a JSON file."""

    def __init__(self, path=None):
        if path is None:
            path = os.environ.get("MCP_BUS_FILE", "./bus.json")
        self.path = os.fspath(path)
        self.messages = []
        self.agents = {}
        self._next_id = 1
        self._load()

    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return
        if not isinstance(data, dict):
            return
        if isinstance(data.get("messages"), list):
            self.messages = data["messages"]
        agents = data.get("agents", {})
        if isinstance(agents, dict):
            self.agents = agents
        elif isinstance(agents, list):
            self.agents = {name: 0.0 for name in agents}
        if self.messages:
            ids = [m.get("id", 0) for m in self.messages if isinstance(m, dict)]
            self._next_id = max(ids, default=0) + 1

    def _save(self):
        parent = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(parent, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=parent, prefix=".bus-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"messages": self.messages, "agents": self.agents}, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def heartbeat(self, agent):
        self._load()  # other processes may have written since startup
        self.agents[agent] = time.time()
        self._save()

    def post_message(self, from_, to="*", text=""):
        self._load()  # other processes may have written since startup
        if not isinstance(from_, str) or not from_.strip():
            raise ValueError("'from' is required")
        if not isinstance(to, str) or not to.strip():
            raise ValueError("'to' must be a non-empty string")
        if not isinstance(text, str):
            raise ValueError("'text' must be a string")
        msg = {"id": self._next_id, "from": from_, "to": to, "text": text, "ts": time.time()}
        self._next_id += 1
        self.messages.append(msg)
        self._save()
        return dict(msg)

    def read_messages(self, agent, since=0, limit=50):
        self._load()  # other processes may have written since startup
        result = [
            dict(m)
            for m in self.messages
            if m.get("id", 0) > since and m.get("from") != agent and m.get("to") in (agent, "*")
        ]
        if limit is not None:
            result = result[:limit]
        return result

    def list_agents(self):
        self._load()  # other processes may have written since startup
        return list(self.agents.keys())
