"""MCP tests. `local_mcp` = real MCP protocol over HTTP against tests/local_mcp_server.py (synthetic data).
These do NOT prove Composio/YouTube/Drive/Notion work — see tests/test_live.py for that."""
import pytest

from config import Settings
from services.base_service import build_arguments, extract_topic, score_tool
from services.collector import check_server, collect_resources
from services.mcp_client import (McpConnection, McpConnectionError, McpValidationError, McpWriteBlocked, ToolInfo,
                                 classify_exception, is_write_tool)

pytestmark = pytest.mark.local_mcp


async def test_tool_discovery(local_mcp_url):  # requirement 6
    log = []
    async with McpConnection("youtube", local_mcp_url, log=log) as c:
        tools = await c.discover_tools()
    names = {t.name: t for t in tools}
    assert {"youtube_search_videos", "drive_find_files", "notion_search", "drive_delete_file"} <= set(names)
    assert names["youtube_search_videos"].read_only and not names["drive_delete_file"].read_only
    assert [e.action for e in log] == ["connect", "list_tools"] and all(e.ok for e in log)


async def test_tool_execution_and_logging(local_mcp_url):  # requirement 7
    log = []
    async with McpConnection("youtube", local_mcp_url, log=log) as c:
        await c.discover_tools()
        res = await c.call_tool("youtube_search_videos", {"query": "python"})
    assert "TESTVID0" in res.content[0].text
    call = [e for e in log if e.action == "call_tool"][0]
    assert call.ok and call.duration_s >= 0 and call.target == "youtube_search_videos"


async def test_arguments_validated_against_schema(local_mcp_url):
    async with McpConnection("youtube", local_mcp_url) as c:
        await c.discover_tools()
        with pytest.raises(McpValidationError):
            await c.call_tool("youtube_search_videos", {"max_results": "not-an-int"})
        with pytest.raises(McpValidationError):
            await c.call_tool("no_such_tool", {})


async def test_write_tools_blocked_by_default(local_mcp_url):
    log = []
    async with McpConnection("drive", local_mcp_url, log=log) as c:
        await c.discover_tools()
        with pytest.raises(McpWriteBlocked):
            await c.call_tool("drive_delete_file", {"file_id": "x"})
    assert not log[-1].ok


async def test_connection_failure_is_reported_clearly():  # requirement 8
    log = []
    with pytest.raises(McpConnectionError) as e:
        async with McpConnection("youtube", "http://127.0.0.1:9/mcp", timeout=5, log=log):
            pass
    assert "Could not reach" in str(e.value) and "Cancelled" not in str(e.value)
    assert log[0].action == "connect" and not log[0].ok


def test_http_status_classification():
    class R:  # mocked HTTP error
        status_code = 401
    err = Exception("boom")
    err.response = R()
    assert classify_exception(err).kind == "auth"
    assert classify_exception(TimeoutError("x")).kind == "timeout"


def test_collect_resources_all_three_servers(local_mcp_url):
    s = Settings(youtube_mcp_url=local_mcp_url, drive_mcp_url=local_mcp_url, notion_mcp_url=local_mcp_url)
    resources, results, log = collect_resources(s, "I want to learn Python basics in 5 days")
    assert {r["source"] for r in resources} == {"youtube", "drive", "notion"}
    assert all(v.status == "ok" for v in results.values())
    assert results["youtube"].executed_tool == "youtube_search_videos"
    assert all(r["url"].startswith("https://") for r in resources)
    assert len({r["id"] for r in resources}) == len(resources)


def test_empty_results_are_reported_not_invented(local_mcp_url):  # requirement 9
    s = Settings(drive_mcp_url=local_mcp_url)
    resources, results, _ = collect_resources(s, "nothing here", sources=("drive",))
    assert resources == [] and results["drive"].status == "empty"


def test_unconfigured_and_failed_servers_do_not_crash_others(local_mcp_url):
    s = Settings(youtube_mcp_url="http://127.0.0.1:9/mcp", drive_mcp_url=local_mcp_url)
    resources, results, _ = collect_resources(s, "python", sources=("youtube", "drive", "notion"))
    assert results["youtube"].status == "failed" and results["drive"].status == "ok"
    assert results["notion"].status == "not_configured"
    assert resources and all(r["source"] == "drive" for r in resources)


def test_check_server(local_mcp_url):
    r = check_server(Settings(notion_mcp_url=local_mcp_url), "notion")
    assert r.status == "connected" and "notion_search" in r.tools_discovered
    assert check_server(Settings(), "notion").status == "not_configured"


def test_tool_selection_and_argument_building():
    search = ToolInfo("YOUTUBE_SEARCH_VIDEOS", "Search youtube videos", {"type": "object", "properties": {"q": {"type": "string"}, "maxResults": {"type": "integer", "maximum": 5}}, "required": ["q"]}, True)
    other = ToolInfo("YOUTUBE_GET_VIDEO_BY_ID", "Get one video", {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}, True)
    assert score_tool(search, ("youtube",)) > score_tool(other, ("youtube",))
    assert build_arguments(search, "py", 8) == {"q": "py", "maxResults": 5}
    needs_more = ToolInfo("search", "", {"type": "object", "properties": {"q": {"type": "string"}, "folder": {"type": "string"}}, "required": ["q", "folder"]}, True)
    assert build_arguments(needs_more, "x") is None  # will not guess required values


def test_write_heuristics_and_topic():
    assert is_write_tool("GOOGLEDRIVE_CREATE_FILE") and is_write_tool("notion_delete_page") and not is_write_tool("youtube_search")
    assert extract_topic("I want to learn Python basics in 5 days") == "Python basics"
