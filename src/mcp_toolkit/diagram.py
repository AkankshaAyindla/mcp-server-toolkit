"""Generate docs/architecture.svg with matplotlib.

Run from the project root:
    python src/mcp_toolkit/diagram.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

HERE = Path(__file__).resolve().parent.parent.parent
OUT = HERE / "docs" / "architecture.svg"

BLUE = "#2563eb"
LIGHT_BLUE = "#dbeafe"
GREEN = "#16a34a"
LIGHT_GREEN = "#dcfce7"
GREY = "#475569"
LIGHT_GREY = "#f1f5f9"


def box(ax, x, y, w, h, title, lines, face, edge):
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.03",
        facecolor=face, edgecolor=edge, linewidth=1.5))
    ax.text(x + w / 2, y + h - 0.18, title, ha="center", va="top",
            fontsize=11, fontweight="bold", color="#0f172a")
    ax.text(x + w / 2, y + h - 0.45, "\n".join(lines), ha="center", va="top",
            fontsize=9, color="#334155")


def arrow(ax, x1, y1, x2, y2, label=""):
    ax.add_patch(FancyArrowPatch(
        (x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=14,
        linewidth=1.5, color=GREY, shrinkA=2, shrinkB=2))
    if label:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.12, label,
                ha="center", va="bottom", fontsize=8, color=GREY)


def main() -> None:
    fig, ax = plt.subplots(figsize=(10, 5.2))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5.2)
    ax.axis("off")

    ax.text(5, 5.0, "mcp-server-toolkit — architecture", ha="center",
            va="center", fontsize=14, fontweight="bold", color="#0f172a")
    ax.text(5, 4.65, "JSON-RPC 2.0 over stdio  •  MCP protocol 2024-11-05  •  pure stdlib server",
            ha="center", va="center", fontsize=9, color=GREY)

    box(ax, 0.3, 2.5, 2.2, 1.6, "MCP Client",
        ["mcp_toolkit.client", "initialize →", "tools/list →", "tools/call →"],
        LIGHT_BLUE, BLUE)
    box(ax, 3.9, 2.5, 2.2, 1.6, "MCP Server",
        ["mcp_toolkit.server", "JSON-RPC dispatch", "initialize / ping", "tools/list / tools/call"],
        LIGHT_GREEN, GREEN)
    box(ax, 7.5, 2.5, 2.2, 1.6, "Tools",
        ["calculator", "summarize (mock LLM)", "search_docs", "get_weather (mock)"],
        LIGHT_GREY, GREY)

    arrow(ax, 2.5, 3.3, 3.9, 3.3)
    arrow(ax, 6.1, 3.3, 7.5, 3.3)

    box(ax, 0.3, 0.4, 4.5, 1.5, "Sample data (synthetic)",
        ["data/sample_docs/*.md — 3 Markdown docs", "searched by the search_docs tool"],
        LIGHT_GREY, GREY)
    box(ax, 5.2, 0.4, 4.5, 1.5, "No network, no API keys",
        ["summarize: deterministic extractive mock LLM", "get_weather: fixed synthetic dataset"],
        LIGHT_GREY, GREY)
    arrow(ax, 8.6, 2.5, 3.0, 1.9, "reads docs")
    arrow(ax, 7.5, 3.3, 7.4, 1.9, "")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, format="svg", bbox_inches="tight")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
