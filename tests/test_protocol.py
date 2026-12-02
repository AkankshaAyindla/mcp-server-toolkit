"""Tests for the MCP protocol layer: handshake, tools/list, ping, errors."""

import json

import pytest

from mcp_toolkit.server import PROTOCOL_VERSION, handle_message


def initialize():
    return handle_message({
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "test-client", "version": "0.1"},
        },
    })


def test_initialize_handshake():
    response = initialize()
    assert response["jsonrpc"] == "2.0"
    assert response["id"] == 1
    result = response["result"]
    assert result["protocolVersion"] == PROTOCOL_VERSION
    assert result["serverInfo"]["name"] == "mcp-server-toolkit"
    assert "tools" in result["capabilities"]


def test_initialized_notification_gets_no_response():
    response = handle_message({
        "jsonrpc": "2.0", "method": "notifications/initialized",
    })
    assert response is None


def test_ping_returns_empty_result():
    response = handle_message({"jsonrpc": "2.0", "id": 2, "method": "ping"})
    assert response == {"jsonrpc": "2.0", "id": 2, "result": {}}


def test_tools_list_returns_four_tools():
    response = handle_message({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
    tools = response["result"]["tools"]
    assert [tool["name"] for tool in tools] == [
        "calculator", "summarize", "search_docs", "get_weather",
    ]
    for tool in tools:
        assert tool["description"]
        assert tool["inputSchema"]["type"] == "object"
        assert "required" in tool["inputSchema"]


def test_tools_call_calculator_via_protocol():
    response = handle_message({
        "jsonrpc": "2.0", "id": 4, "method": "tools/call",
        "params": {"name": "calculator", "arguments": {"expression": "2 * (3 + 4)"}},
    })
    content = response["result"]["content"]
    assert content[0]["type"] == "text"
    assert json.loads(content[0]["text"]) == {"expression": "2 * (3 + 4)", "result": 14}
    assert response["result"]["isError"] is False


def test_tools_call_unknown_tool_is_invalid_params_error():
    response = handle_message({
        "jsonrpc": "2.0", "id": 5, "method": "tools/call",
        "params": {"name": "nope", "arguments": {}},
    })
    assert response["error"]["code"] == -32602
    assert "unknown tool" in response["error"]["message"]


def test_unknown_method_is_method_not_found():
    response = handle_message({
        "jsonrpc": "2.0", "id": 6, "method": "resources/list",
    })
    assert response["error"]["code"] == -32601


def test_invalid_request_missing_jsonrpc():
    response = handle_message({"id": 7, "method": "ping"})
    assert response["error"]["code"] == -32600


def test_tool_error_is_flagged_not_a_protocol_error():
    """A tool-level error (e.g. division by zero) is isError=True, not a -32xxx."""
    response = handle_message({
        "jsonrpc": "2.0", "id": 8, "method": "tools/call",
        "params": {"name": "calculator", "arguments": {"expression": "1 / 0"}},
    })
    assert "error" not in response
    assert response["result"]["isError"] is True
    payload = json.loads(response["result"]["content"][0]["text"])
    assert payload["error"] == "division by zero"
