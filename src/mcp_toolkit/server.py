"""Stdio JSON-RPC MCP server (protocol version 2024-11-05).

Pure stdlib: reads newline-delimited JSON-RPC 2.0 messages from stdin and
writes responses to stdout. Implements the minimum of the Model Context
Protocol a client needs:

- ``initialize`` — capability handshake (protocol version, server info)
- ``notifications/initialized`` — no-op acknowledgement (a notification)
- ``ping`` — liveness check
- ``tools/list`` — the four tools from :mod:`mcp_toolkit.tools`
- ``tools/call`` — invoke a tool by name with arguments

Tool results follow the MCP content convention: a list of
``{"type": "text", "text": <json>}`` blocks. Errors use the standard
JSON-RPC error codes (-32600 invalid request, -32601 method not found,
-32602 invalid params, -32603 internal error).

Run with ``python main.py`` or ``python -m mcp_toolkit.server``.
"""

from __future__ import annotations

import json
import sys
from typing import Any

from mcp_toolkit.tools import TOOL_DEFINITIONS, TOOL_FUNCTIONS

PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "mcp-server-toolkit"
SERVER_VERSION = "1.0.0"


class MCPError(Exception):
    """A JSON-RPC error to return to the client."""

    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


# ---------------------------------------------------------------------------
# JSON-RPC plumbing
# ---------------------------------------------------------------------------

def _response(request_id: Any, result: Any) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error_response(request_id: Any, code: int, message: str) -> dict:
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": code, "message": message},
    }


def _send(message: dict) -> None:
    sys.stdout.write(json.dumps(message) + "\n")
    sys.stdout.flush()


# ---------------------------------------------------------------------------
# Method handlers
# ---------------------------------------------------------------------------

def _handle_initialize(params: dict) -> dict:
    """Handshake: confirm the protocol version and describe this server."""
    client_version = params.get("protocolVersion", PROTOCOL_VERSION)
    return {
        "protocolVersion": PROTOCOL_VERSION,
        "capabilities": {"tools": {}},
        "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        "clientProtocolVersion": client_version,
    }


def _handle_tools_list(_params: dict) -> dict:
    return {"tools": TOOL_DEFINITIONS}


def _handle_tools_call(params: dict) -> dict:
    """Invoke a tool and wrap its result in MCP text content blocks."""
    name = params.get("name")
    arguments = params.get("arguments") or {}
    if not isinstance(name, str) or name not in TOOL_FUNCTIONS:
        raise MCPError(-32602, f"unknown tool: {name!r}")
    if not isinstance(arguments, dict):
        raise MCPError(-32602, "arguments must be an object")

    try:
        result = TOOL_FUNCTIONS[name](**arguments)
    except TypeError as exc:
        raise MCPError(-32602, f"invalid arguments for tool {name!r}: {exc}") from exc

    is_error = isinstance(result, dict) and "error" in result
    return {
        "content": [{"type": "text", "text": json.dumps(result)}],
        "isError": is_error,
    }


def handle_message(message: dict) -> dict | None:
    """Dispatch one decoded JSON-RPC message.

    Returns the response dict, or ``None`` for notifications (no reply).
    """
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return _error_response(message.get("id") if isinstance(message, dict) else None,
                               -32600, "invalid request: expected a JSON-RPC 2.0 object")

    method = message.get("method")
    params = message.get("params") or {}
    request_id = message.get("id")
    is_notification = request_id is None

    if not isinstance(method, str):
        return _error_response(request_id, -32600, "invalid request: missing method")
    if not isinstance(params, dict):
        return _error_response(request_id, -32602, "params must be an object")

    try:
        if method == "initialize":
            result = _handle_initialize(params)
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = _handle_tools_list(params)
        elif method == "tools/call":
            result = _handle_tools_call(params)
        elif method.startswith("notifications/"):
            return None  # notifications get no response
        else:
            raise MCPError(-32601, f"method not found: {method}")
    except MCPError as exc:
        if is_notification:
            return None
        return _error_response(request_id, exc.code, exc.message)
    except Exception as exc:  # pragma: no cover - defensive
        if is_notification:
            return None
        return _error_response(request_id, -32603, f"internal error: {exc}")

    if is_notification:
        return None
    return _response(request_id, result)


def serve() -> None:
    """Read requests from stdin, write responses to stdout, until EOF."""
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            _send(_error_response(None, -32700, "parse error: not valid JSON"))
            continue
        response = handle_message(message)
        if response is not None:
            _send(response)


if __name__ == "__main__":
    serve()
