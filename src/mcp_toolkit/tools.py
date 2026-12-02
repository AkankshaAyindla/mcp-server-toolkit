"""Tool implementations for the MCP server.

Every tool is a plain, typed function returning a JSON-serialisable dict.
Tool metadata (name, description, JSON Schema for inputs) lives in
``TOOL_DEFINITIONS`` so the server can answer ``tools/list`` directly from
this module. All demo data is synthetic and labelled as such; nothing here
calls a real LLM or a real weather API.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

SAMPLE_DOCS_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "sample_docs"


def _error(message: str) -> dict:
    """Standard error payload returned by tools on invalid input."""
    return {"error": message}


# ---------------------------------------------------------------------------
# Tool 1: calculator
# ---------------------------------------------------------------------------

def calculator(expression: str) -> dict:
    """Safely evaluate a basic arithmetic expression.

    Supported: ``+ - * / % **`` and parentheses, plus ``sqrt()``.
    Anything else (names, attribute access, calls) is rejected — the
    expression is parsed with ``ast`` and only whitelisted nodes are allowed.
    """
    import ast

    if not isinstance(expression, str) or not expression.strip():
        return _error("expression must be a non-empty string")

    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError:
        return _error(f"invalid expression: {expression!r}")

    allowed_nodes = (
        ast.Expression, ast.BinOp, ast.UnaryOp, ast.Call, ast.Name,
        ast.Load, ast.Constant,
        ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Mod, ast.Pow,
        ast.USub, ast.UAdd, ast.FloorDiv,
    )
    for node in ast.walk(tree):
        if not isinstance(node, allowed_nodes):
            return _error(f"unsupported syntax in expression: {expression!r}")
        if isinstance(node, ast.Call):
            if not (isinstance(node.func, ast.Name) and node.func.id == "sqrt"):
                return _error("only sqrt() is supported as a function call")
        if isinstance(node, ast.Name) and node.id != "sqrt":
            return _error(f"unknown name: {node.id!r}")

    try:
        result = eval(  # noqa: S307 - expression is AST-whitelisted above
            compile(tree, "<calculator>", "eval"),
            {"__builtins__": {}, "sqrt": math.sqrt},
            {},
        )
    except ZeroDivisionError:
        return _error("division by zero")
    except Exception as exc:  # e.g. sqrt of a negative number
        return _error(f"evaluation failed: {exc}")

    return {"expression": expression, "result": result}


# ---------------------------------------------------------------------------
# Tool 2: summarise (mock LLM — deterministic, extractive, offline)
# ---------------------------------------------------------------------------

_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")

_STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "of", "to", "in", "on", "for",
    "with", "is", "are", "was", "were", "it", "its", "this", "that",
    "as", "at", "by", "from", "be", "has", "have", "had", "not", "we",
    "you", "they", "he", "she", "i", "our", "their", "his", "her",
}


def summarize(text: str, max_sentences: int = 3) -> dict:
    """Extractive summary: returns the highest-scoring sentences.

    Scoring is word-frequency based (a classic TextRank-lite baseline).
    This is a *mock* LLM: it runs fully offline and deterministically, so
    the demo is reproducible without any API key. The ``model`` field says
    so explicitly in every response.
    """
    if not isinstance(text, str) or not text.strip():
        return _error("text must be a non-empty string")
    if not isinstance(max_sentences, int) or max_sentences < 1:
        return _error("max_sentences must be a positive integer")

    sentences = [s.strip() for s in _SENTENCE_RE.split(text.strip()) if s.strip()]
    if len(sentences) <= max_sentences:
        summary = " ".join(sentences)
        return {
            "summary": summary,
            "sentences_used": len(sentences),
            "sentences_total": len(sentences),
            "model": "mock-extractive-v1 (offline, no real LLM call)",
        }

    words = re.findall(r"[a-z0-9]+", text.lower())
    freq: dict[str, int] = {}
    for word in words:
        if word not in _STOPWORDS:
            freq[word] = freq.get(word, 0) + 1

    scored = []
    for idx, sentence in enumerate(sentences):
        tokens = re.findall(r"[a-z0-9]+", sentence.lower())
        score = sum(freq.get(tok, 0) for tok in tokens) / max(len(tokens), 1)
        scored.append((score, idx, sentence))

    top = sorted(scored, key=lambda item: (-item[0], item[1]))[:max_sentences]
    top.sort(key=lambda item: item[1])  # keep original order
    return {
        "summary": " ".join(sentence for _, _, sentence in top),
        "sentences_used": len(top),
        "sentences_total": len(sentences),
        "model": "mock-extractive-v1 (offline, no real LLM call)",
    }


# ---------------------------------------------------------------------------
# Tool 3: search_docs — keyword search over bundled sample documents
# ---------------------------------------------------------------------------

def search_docs(query: str, docs_dir: str | Path | None = None) -> dict:
    """Keyword search over the bundled sample documents.

    Returns one snippet per matching document, ranked by match count.
    The documents are synthetic Markdown files written for this demo.
    """
    if not isinstance(query, str) or not query.strip():
        return _error("query must be a non-empty string")

    directory = Path(docs_dir) if docs_dir is not None else SAMPLE_DOCS_DIR
    if not directory.is_dir():
        return _error(f"docs directory not found: {directory}")

    terms = [term.lower() for term in re.findall(r"[a-z0-9]+", query.lower())]
    results = []
    for path in sorted(directory.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        lowered = text.lower()
        matches = sum(lowered.count(term) for term in terms)
        if matches == 0:
            continue
        # Snippet: first line containing any query term.
        snippet = ""
        for line in text.splitlines():
            if any(term in line.lower() for term in terms):
                snippet = line.strip()
                break
        results.append({
            "file": path.name,
            "matches": matches,
            "snippet": snippet,
        })

    results.sort(key=lambda item: -item["matches"])
    return {
        "query": query,
        "results": results,
        "documents_searched": len(list(directory.glob("*.md"))),
        "note": "synthetic sample documents bundled with this demo",
    }


# ---------------------------------------------------------------------------
# Tool 4: get_weather — mock weather for a small set of synthetic cities
# ---------------------------------------------------------------------------

MOCK_WEATHER: dict[str, dict] = {
    "springfield": {"city": "Springfield", "temperature_c": 18, "condition": "partly cloudy", "humidity_pct": 55, "wind_kph": 12},
    "shelbyville": {"city": "Shelbyville", "temperature_c": 24, "condition": "sunny", "humidity_pct": 40, "wind_kph": 8},
    "ogdenville": {"city": "Ogdenville", "temperature_c": 9, "condition": "rainy", "humidity_pct": 82, "wind_kph": 21},
    "north haverbrook": {"city": "North Haverbrook", "temperature_c": -2, "condition": "snowy", "humidity_pct": 70, "wind_kph": 15},
}


def get_weather(city: str) -> dict:
    """Return mock weather for a city from the fixed synthetic dataset.

    No live API is called. Unknown cities return a helpful error listing
    the cities the mock provider knows about.
    """
    if not isinstance(city, str) or not city.strip():
        return _error("city must be a non-empty string")

    key = city.strip().lower()
    if key not in MOCK_WEATHER:
        return _error(
            f"unknown city {city!r} — mock provider covers: "
            + ", ".join(sorted(MOCK_WEATHER))
        )
    return {**MOCK_WEATHER[key], "source": "mock-weather-v1 (synthetic data)"}


# ---------------------------------------------------------------------------
# Tool registry — the single source of truth for tools/list
# ---------------------------------------------------------------------------

TOOL_DEFINITIONS: list[dict] = [
    {
        "name": "calculator",
        "description": "Evaluate a basic arithmetic expression (+, -, *, /, %, **, parentheses, sqrt()).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "Arithmetic expression, e.g. '2 * (3 + 4)'"},
            },
            "required": ["expression"],
        },
    },
    {
        "name": "summarize",
        "description": "Extractive summary of a text using a deterministic offline mock LLM (no API key, no network).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Text to summarise"},
                "max_sentences": {"type": "integer", "description": "Maximum sentences in the summary", "default": 3},
            },
            "required": ["text"],
        },
    },
    {
        "name": "search_docs",
        "description": "Keyword search over the bundled synthetic sample documents.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search terms, e.g. 'prompt engineering'"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_weather",
        "description": "Mock weather for a city from a fixed synthetic dataset (no live API).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "City name, e.g. 'Springfield'"},
            },
            "required": ["city"],
        },
    },
]

TOOL_FUNCTIONS = {
    "calculator": calculator,
    "summarize": summarize,
    "search_docs": search_docs,
    "get_weather": get_weather,
}
