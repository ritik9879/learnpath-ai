"""Orchestrates the three MCP services and returns resources + honest status."""
from __future__ import annotations

from typing import Callable, Optional

from config import Settings
from services.base_service import ServiceResult, extract_topic
from services.drive_service import DriveService
from services.notion_service import NotionService
from services.youtube_service import YouTubeService

SERVICES = {"youtube": YouTubeService(), "drive": DriveService(), "notion": NotionService()}


def collect_resources(settings: Settings, goal: str, sources=("youtube", "drive", "notion"), log: Optional[list] = None,
                      progress: Optional[Callable[[str], None]] = None):
    """Return (resources, {server: ServiceResult}, log). Failures are isolated per server."""
    log = log if log is not None else []
    topic = extract_topic(goal)
    results: dict[str, ServiceResult] = {}
    for name, svc in SERVICES.items():
        if name not in sources:
            continue
        if progress:
            progress(f"Querying {name} MCP server…")
        results[name] = svc.fetch(settings, topic, log)
    resources = [r for res in results.values() for r in res.resources]
    return resources, results, log


def check_server(settings: Settings, server: str, log: Optional[list] = None) -> ServiceResult:
    """Connect + tools/list only (no search). Used by the 'Test connection' buttons."""
    from services.mcp_client import McpConnection, McpError, run_async
    log = log if log is not None else []
    res = ServiceResult(server)
    if not settings.url_for(server):
        res.error = "MCP URL not configured."
        return res

    async def go():
        async with McpConnection(server, settings.url_for(server), settings.composio_api_key,
                                 settings.mcp_timeout, log) as conn:
            tools = await conn.discover_tools()
            res.status = "connected"
            res.tools_discovered = [t.name for t in tools]
            res.read_only_tools = [t.name for t in tools if t.read_only]
    try:
        run_async(go())
    except McpError as e:
        from utils import redact
        res.status = {"auth": "auth_failed", "timeout": "timeout"}.get(e.kind, "failed")
        res.error = redact(str(e))
    return res
