"""Tests for each tool implementation."""

from mcp_toolkit.tools import (
    MOCK_WEATHER,
    TOOL_DEFINITIONS,
    calculator,
    get_weather,
    search_docs,
    summarize,
)


# --- calculator ------------------------------------------------------------

def test_calculator_basic_arithmetic():
    assert calculator("2 * (3 + 4) ** 2 - 10") == {
        "expression": "2 * (3 + 4) ** 2 - 10", "result": 88,
    }
    assert calculator("sqrt(16) + 1")["result"] == 5.0
    assert calculator("10 % 3")["result"] == 1


def test_calculator_division_by_zero():
    assert calculator("1 / 0") == {"error": "division by zero"}


def test_calculator_rejects_code_injection():
    # Attribute access, imports and other names must never execute.
    assert "error" in calculator("__import__('os').system('echo hi')")
    assert "error" in calculator("open('/etc/passwd').read()")
    assert "error" in calculator("x + 1")


def test_calculator_rejects_bad_syntax():
    assert "error" in calculator("2 +")
    assert "error" in calculator("")


# --- summarize -------------------------------------------------------------

SAMPLE_TEXT = (
    "Model Context Protocol (MCP) is an open standard for connecting "
    "AI applications to external data and tools. MCP servers expose "
    "resources, prompts, and tools through a simple JSON-RPC interface "
    "over stdio or HTTP. Clients such as Claude Desktop or an IDE "
    "plugin can discover those tools and call them on behalf of the "
    "user. Because the protocol is standardised, one server works "
    "with many clients, and one client works with many servers. "
    "That interoperability is why MCP has become a common way to give "
    "language models safe, structured access to the real world."
)


def test_summarize_returns_top_sentences_in_order():
    result = summarize(SAMPLE_TEXT, max_sentences=2)
    assert result["sentences_used"] == 2
    assert result["sentences_total"] == 5
    assert "mock" in result["model"]
    # The two returned sentences must come from the original text, in order.
    assert result["summary"].count(".") >= 2
    assert result["summary"].split(". ")[0] in SAMPLE_TEXT


def test_summarize_short_text_returns_it_whole():
    result = summarize("One sentence only.", max_sentences=3)
    assert result["summary"] == "One sentence only."
    assert result["sentences_used"] == 1


def test_summarize_rejects_empty_text():
    assert "error" in summarize("   ")
    assert "error" in summarize("Some text.", max_sentences=0)


# --- search_docs -----------------------------------------------------------

def test_search_docs_finds_prompt_doc():
    result = search_docs("prompt engineering")
    assert result["documents_searched"] == 3
    assert result["results"][0]["file"] == "prompt-engineering.md"
    assert result["results"][0]["matches"] > 0
    assert result["results"][0]["snippet"]


def test_search_docs_no_match_returns_empty_list():
    result = search_docs("quantum cryptography")
    assert result["results"] == []


def test_search_docs_rejects_empty_query():
    assert "error" in search_docs("")


# --- get_weather -----------------------------------------------------------

def test_get_weather_known_city():
    result = get_weather("Springfield")
    assert result == {**MOCK_WEATHER["springfield"],
                      "source": "mock-weather-v1 (synthetic data)"}
    assert result["temperature_c"] == 18


def test_get_weather_case_insensitive():
    assert get_weather("SHELBYVILLE")["condition"] == "sunny"


def test_get_weather_unknown_city_lists_coverage():
    result = get_weather("Paris")
    assert "error" in result
    assert "springfield" in result["error"]


# --- registry consistency --------------------------------------------------

def test_tool_registry_matches_definitions():
    from mcp_toolkit.tools import TOOL_FUNCTIONS

    assert set(TOOL_FUNCTIONS) == {t["name"] for t in TOOL_DEFINITIONS}
    assert len(TOOL_DEFINITIONS) == 4
