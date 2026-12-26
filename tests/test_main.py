import json
import os

import pytest

import main as bus
from store import MessageStore


@pytest.fixture(autouse=True)
def fresh_bus(tmp_path, monkeypatch):
    monkeypatch.setenv("MCP_BUS_FILE", str(tmp_path / "bus.json"))
    bus._reset_store_cache()
    yield
    bus._reset_store_cache()


def call(name, arguments):
    resp = bus.handle_request(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
         "params": {"name": name, "arguments": arguments}}
    )
    result = resp["result"]
    return result, json.loads(result["content"][0]["text"])


def test_initialize():
    resp = bus.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert resp["result"]["serverInfo"] == {"name": "mcp-message-bus", "version": "0.1.0"}
    assert "tools" in resp["result"]["capabilities"]


def test_notification_returns_none():
    assert bus.handle_request({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_ping():
    assert bus.handle_request({"jsonrpc": "2.0", "id": 2, "method": "ping"})["result"] == {}


def test_tools_list_uses_spec_field_names():
    resp = bus.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    tools = {t["name"]: t for t in resp["result"]["tools"]}
    assert set(tools) == {"heartbeat", "post_message", "read_messages", "list_agents"}
    assert set(tools["post_message"]["inputSchema"]["properties"]) == {"from", "to", "text"}
    assert set(tools["read_messages"]["inputSchema"]["properties"]) == {"agent", "since", "limit"}


def test_heartbeat_and_list_agents():
    result, data = call("heartbeat", {"agent": "alice"})
    assert result["isError"] is False
    assert data == {"ok": True, "agent": "alice"}
    call("heartbeat", {"agent": "alice"})  # duplicate: no double registration
    call("heartbeat", {"agent": "bob"})
    _, data = call("list_agents", {})
    assert data == {"agents": ["alice", "bob"]}


def test_post_and_read_filtering():
    call("heartbeat", {"agent": "alice"})
    call("heartbeat", {"agent": "bob"})
    _, posted = call("post_message", {"from": "alice", "to": "bob", "text": "hello bob"})
    assert posted["id"] == 1 and posted["from"] == "alice" and posted["to"] == "bob"
    call("post_message", {"from": "alice", "to": "carol", "text": "hello carol"})
    call("post_message", {"from": "alice", "text": "broadcast"})
    call("post_message", {"from": "bob", "to": "*", "text": "bob says hi"})
    _, data = call("read_messages", {"agent": "bob"})
    texts = [m["text"] for m in data["messages"]]
    assert texts == ["hello bob", "broadcast"]
    assert data["next_since"] == 3
    _, data = call("read_messages", {"agent": "carol"})
    assert [m["text"] for m in data["messages"]] == ["hello carol", "broadcast", "bob says hi"]


def test_read_since_and_limit():
    call("post_message", {"from": "alice", "text": "one"})
    call("post_message", {"from": "alice", "text": "two"})
    call("post_message", {"from": "alice", "text": "three"})
    _, data = call("read_messages", {"agent": "bob", "since": 1, "limit": 1})
    assert [m["text"] for m in data["messages"]] == ["two"]
    assert data["next_since"] == 2


def test_invalid_input_is_error():
    result, data = call("post_message", {"to": "bob", "text": "no sender"})
    assert result["isError"] is True
    result, _ = call("read_messages", {"agent": "bob", "since": -1})
    assert result["isError"] is True
    result, _ = call("heartbeat", {"agent": ""})
    assert result["isError"] is True


def test_unknown_method_and_tool():
    resp = bus.handle_request({"jsonrpc": "2.0", "id": 9, "method": "nope"})
    assert resp["error"]["code"] == -32601
    result, _ = call("explode", {})
    assert result["isError"] is True


def test_malformed_json():
    resp = bus.handle_request("{not json")
    assert resp["error"]["code"] == -32700
    resp = bus.handle_request("42")
    assert resp["error"]["code"] == -32700


def test_store_persists_across_instances(tmp_path):
    path = str(tmp_path / "bus.json")
    first = MessageStore(path)
    first.heartbeat("alice")
    first.post_message("alice", "bob", "persisted")
    second = MessageStore(path)
    assert second.list_agents() == ["alice"]
    assert [m["text"] for m in second.read_messages("bob")] == ["persisted"]
    posted = second.post_message("bob", "alice", "reply")
    assert posted["id"] == 2  # ids stay monotonic after reload
