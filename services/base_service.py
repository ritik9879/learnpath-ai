"""Shared logic for YouTube / Drive / Notion services.

Design: tools are DISCOVERED at runtime; we never hardcode a Composio/Pipedream
tool name. We score discovered read-only tools by keywords, build arguments from
the tool's own JSON schema, validate them, execute, and parse whatever the real
server returned. If nothing parseable comes back we report 0 resources rather
than inventing any.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Optional

from config import Settings
from services.mcp_client import (McpConnection, McpError, McpValidationError, LogEntry, ToolInfo)
from utils import is_safe_link, redact

QUERY_KEYS = ["query", "q", "search_query", "searchquery", "search", "keyword", "keywords", "text",
              "term", "search_term", "name", "title", "fulltext"]
LIMIT_KEYS = ["max_results", "maxresults", "limit", "page_size", "pagesize", "top", "count", "num_results"]


@dataclass
class ServiceResult:
    server: str
    status: str = "not_configured"      # not_configured | connected | auth_failed | timeout | failed | empty | ok
    tools_discovered: list = field(default_factory=list)     # names
    read_only_tools: list = field(default_factory=list)
    executed_tool: str = ""
    resources: list = field(default_factory=list)
    error: str = ""
    raw_preview: str = ""


def extract_topic(goal: str) -> str:
    """'I want to learn Python basics in 5 days' -> 'Python basics'."""
    s = goal.strip()
    s = re.sub(r"(?i)\b(i\s+want\s+to|i\s+would\s+like\s+to|help\s+me|please)\b", " ", s)
    s = re.sub(r"(?i)\b(learn|study|master|understand|get\s+started\s+with)\b", " ", s)
    s = re.sub(r"(?i)\b(in|within|over|for)\s+\d+\s*(days?|weeks?|months?)\b", " ", s)
    s = re.sub(r"\s+", " ", s).strip(" .,-")
    return s or goal.strip()


def score_tool(tool: ToolInfo, keywords: Iterable[str]) -> int:
    name, desc = tool.name.lower(), (tool.description or "").lower()
    score = 0
    for verb, w in (("search", 4), ("find", 3), ("query", 3), ("list", 2), ("fetch", 1)):
        if verb in name:
            score += w
        elif verb in desc[:200]:
            score += 1
    for k in keywords:
        if k in name:
            score += 3
        elif k in desc[:300]:
            score += 1
    if "by_id" in name or name.endswith("_get") or name.startswith("get_"):
        score -= 2
    return score


def build_arguments(tool: ToolInfo, query: str, max_results: int = 8) -> Optional[dict]:
    """Fill arguments from the tool's own schema. Return None if impossible."""
    schema = tool.input_schema or {}
    props: dict = schema.get("properties", {}) or {}
    required: list = schema.get("required", []) or []
    args: dict = {}
    lowmap = {k.lower().replace("-", "_"): k for k in props}
    qkey = next((lowmap[k] for k in QUERY_KEYS if k in lowmap), None)
    if qkey is None:
        string_props = [k for k, v in props.items() if (v or {}).get("type") == "string"]
        if len(string_props) == 1 and string_props[0] in required:
            qkey = string_props[0]
    if qkey:
        args[qkey] = query
    lkey = next((lowmap[k] for k in LIMIT_KEYS if k in lowmap), None)
    if lkey:
        lp = props[lkey] or {}
        cap = lp.get("maximum")
        args[lkey] = min(max_results, cap) if isinstance(cap, (int, float)) else max_results
    for r in required:
        if r in args:
            continue
        p = props.get(r, {}) or {}
        if "default" in p:
            args[r] = p["default"]
        elif p.get("enum"):
            args[r] = p["enum"][0]
        elif p.get("type") == "boolean":
            args[r] = False
        else:
            return None  # required argument we cannot honestly fill
    return args


def result_text(result: Any) -> str:
    parts = []
    sc = getattr(result, "structured_content", None) or getattr(result, "structuredContent", None)
    if sc:
        parts.append(json.dumps(sc))
    for c in getattr(result, "content", []) or []:
        t = getattr(c, "text", None)
        if t:
            parts.append(t)
    return "\n".join(parts)


def parse_json_blocks(text: str) -> list:
    out = []
    for chunk in text.split("\n"):
        chunk = chunk.strip()
        if chunk[:1] in "{[":
            try:
                out.append(json.loads(chunk))
            except json.JSONDecodeError:
                pass
    if not out:
        try:
            out.append(json.loads(text))
        except json.JSONDecodeError:
            pass
    return out


def walk_dicts(obj: Any, depth: int = 0):
    """Yield every dict inside a nested JSON structure."""
    if depth > 8:
        return
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from walk_dicts(v, depth + 1)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk_dicts(v, depth + 1)


def clip(s: Any, n: int = 300) -> str:
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s[:n] + ("…" if len(s) > n else "")


class BaseResourceService:
    server = ""
    keywords: tuple = ()
    id_prefix = ""

    def normalize(self, records: list[dict]) -> list[dict]:  # implemented by subclasses
        raise NotImplementedError

    def make_query(self, topic: str) -> str:
        return topic

    def fetch(self, settings: Settings, topic: str, log: list, max_results: int = 8,
              progress: Optional[Callable[[str], None]] = None) -> ServiceResult:
        from services.mcp_client import run_async
        res = ServiceResult(self.server)
        url = settings.url_for(self.server)
        if not url:
            res.error = "MCP URL not configured."
            return res
        try:
            return run_async(self._fetch_async(settings, topic, log, max_results, res))
        except McpError as e:
            res.status = {"auth": "auth_failed", "timeout": "timeout"}.get(e.kind, "failed")
            res.error = redact(str(e))
            return res
        except Exception as e:  # noqa: BLE001
            res.status = "failed"
            res.error = redact(f"{type(e).__name__}: {e}")[:300]
            return res

    async def _fetch_async(self, settings, topic, log, max_results, res: ServiceResult) -> ServiceResult:
        query = self.make_query(topic)
        async with McpConnection(self.server, settings.url_for(self.server), settings.composio_api_key,
                                 settings.mcp_timeout, log) as conn:
            res.status = "connected"
            tools = await conn.discover_tools()
            res.tools_discovered = [t.name for t in tools]
            res.read_only_tools = [t.name for t in tools if t.read_only]
            candidates = sorted((t for t in tools if t.read_only), key=lambda t: score_tool(t, self.keywords), reverse=True)
            candidates = [t for t in candidates if score_tool(t, self.keywords) > 0][:3]
            if not candidates:
                res.status, res.error = "failed", "No suitable read-only search tool was discovered on this server."
                return res
            last_err = ""
            for tool in candidates:
                args = build_arguments(tool, query, max_results)
                if args is None:
                    last_err = f"Could not build valid arguments for '{tool.name}'."
                    continue
                try:
                    result = await conn.call_tool(tool.name, args)
                except McpValidationError as e:
                    last_err = str(e)
                    continue
                res.executed_tool = tool.name
                text = result_text(result)
                res.raw_preview = redact(clip(text, 400))
                records = [d for blk in parse_json_blocks(text) for d in walk_dicts(blk)]
                items = self.normalize(records)
                seen, uniq = set(), []
                for it in items:
                    key = it.get("url") or it["title"]
                    if key not in seen:
                        seen.add(key)
                        uniq.append(it)
                for i, it in enumerate(uniq[:max_results], 1):
                    it["id"] = f"{self.id_prefix}{i}"
                res.resources = uniq[:max_results]
                res.status = "ok" if res.resources else "empty"
                if not res.resources:
                    res.error = "The tool ran but returned no parseable resources."
                return res
            res.status, res.error = "failed", last_err or "No tool could be executed."
            return res


def make_resource(source: str, title: str, url: str = "", description: str = "", meta: Optional[dict] = None) -> dict:
    return {"id": "", "source": source, "title": clip(title, 160), "url": url if is_safe_link(url) else "",
            "description": clip(description, 300), "meta": meta or {}}
