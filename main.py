#!/usr/bin/env python3
"""Entry point: run the MCP server over stdio.

Usage:
    python main.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from mcp_toolkit.server import serve  # noqa: E402

if __name__ == "__main__":
    serve()
