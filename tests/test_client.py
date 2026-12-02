"""End-to-end smoke test: spawn the real server over stdio via the client.

Covers the full path — subprocess, handshake, tools/list, and one call per
tool — exactly as a user would exercise it with ``python -m mcp_toolkit.client``.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from mcp_toolkit.client import SAMPLE_CALLS, MCPClient  # noqa: E402


def test_client_end_to_end():
    client = MCPClient()
    try:
        handshake = client.initialize()
        assert handshake["serverInfo"]["name"] == "mcp-server-toolkit"

        tools = client.list_tools()
        assert [tool["name"] for tool in tools] == [
            "calculator", "summarize", "search_docs", "get_weather",
        ]

        for name, arguments in SAMPLE_CALLS:
            result = client.call_tool(name, arguments)
            assert "error" not in result, f"{name} returned an error: {result}"
    finally:
        client.close()


def test_client_calculator_result_is_correct():
    client = MCPClient()
    try:
        client.initialize()
        result = client.call_tool("calculator", {"expression": "2 * (3 + 4) ** 2 - 10"})
        assert result["result"] == 88
    finally:
        client.close()
