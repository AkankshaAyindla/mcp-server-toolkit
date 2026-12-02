"""Minimal MCP client over stdio.

Spawns the server as a subprocess, performs the ``initialize`` handshake,
lists the available tools, then calls each one with a sample argument and
prints the results. This is the smoke test for the whole project:

    python -m mcp_toolkit.client

Exit code 0 means the handshake succeeded and every tool call returned a
non-error result.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
SERVER_MODULE = "mcp_toolkit.server"
PROTOCOL_VERSION = "2024-11-05"

# One sample call per tool, in tools/list order.
SAMPLE_CALLS: list[tuple[str, dict]] = [
    ("calculator", {"expression": "2 * (3 + 4) ** 2 - 10"}),
    (
        "summarize",
        {
            "text": (
                "Model Context Protocol (MCP) is an open standard for connecting "
                "AI applications to external data and tools. MCP servers expose "
                "resources, prompts, and tools through a simple JSON-RPC interface "
                "over stdio or HTTP. Clients such as Claude Desktop or an IDE "
                "plugin can discover those tools and call them on behalf of the "
                "user. Because the protocol is standardised, one server works "
                "with many clients, and one client works with many servers. "
                "That interoperability is why MCP has become a common way to give "
                "language models safe, structured access to the real world."
            ),
            "max_sentences": 2,
        },
    ),
    ("search_docs", {"query": "prompt engineering"}),
    ("get_weather", {"city": "Springfield"}),
]


class MCPClient:
    """A tiny JSON-RPC client speaking to the server over stdio pipes."""

    def __init__(self) -> None:
        env = dict(os.environ)
        src_dir = str(PROJECT_ROOT / "src")
        env["PYTHONPATH"] = src_dir + os.pathsep + env.get("PYTHONPATH", "")
        self._proc = subprocess.Popen(
            [sys.executable, "-m", SERVER_MODULE],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            cwd=PROJECT_ROOT,
            env=env,
        )
        self._next_id = 0

    def _request(self, method: str, params: dict) -> dict:
        """Send a request and return the decoded result (raises on error)."""
        self._next_id += 1
        request = {
            "jsonrpc": "2.0",
            "id": self._next_id,
            "method": method,
            "params": params,
        }
        assert self._proc.stdin is not None and self._proc.stdout is not None
        self._proc.stdin.write(json.dumps(request) + "\n")
        self._proc.stdin.flush()
        response = json.loads(self._proc.stdout.readline())
        if "error" in response:
            raise RuntimeError(f"{method} failed: {response['error']}")
        return response["result"]

    def _notify(self, method: str) -> None:
        assert self._proc.stdin is not None
        self._proc.stdin.write(
            json.dumps({"jsonrpc": "2.0", "method": method}) + "\n"
        )
        self._proc.stdin.flush()

    def initialize(self) -> dict:
        """Run the MCP handshake and return the server's initialize result."""
        result = self._request(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "mcp-toolkit-client", "version": "1.0.0"},
            },
        )
        self._notify("notifications/initialized")
        return result

    def list_tools(self) -> list[dict]:
        """Return the server's tool definitions."""
        return self._request("tools/list", {})["tools"]

    def call_tool(self, name: str, arguments: dict) -> dict:
        """Call a tool and return its parsed JSON result."""
        result = self._request(
            "tools/call", {"name": name, "arguments": arguments}
        )
        text = result["content"][0]["text"]
        return json.loads(text)

    def close(self) -> None:
        """Close stdin (server exits on EOF) and wait for the process."""
        if self._proc.stdin is not None:
            self._proc.stdin.close()
        self._proc.wait(timeout=10)


def main() -> int:
    """Run the handshake, list tools, call each one, print everything."""
    client = MCPClient()
    try:
        handshake = client.initialize()
        print(
            f"Connected to {handshake['serverInfo']['name']} "
            f"v{handshake['serverInfo']['version']} "
            f"(protocol {handshake['protocolVersion']})"
        )

        tools = client.list_tools()
        print(f"\nTools available ({len(tools)}):")
        for tool in tools:
            print(f"  - {tool['name']}: {tool['description']}")

        print("\nCalling each tool:")
        for name, arguments in SAMPLE_CALLS:
            result = client.call_tool(name, arguments)
            print(f"\n  {name}{arguments}")
            print(f"  -> {json.dumps(result, indent=2)}")
        print("\nAll tool calls succeeded.")
        return 0
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
