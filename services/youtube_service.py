"""YouTube MCP service using Composio dynamic tool discovery."""

from __future__ import annotations

import json
import re
import jsonschema

from services.base_service import (
    BaseResourceService,
    make_resource,
    result_text,
    parse_json_blocks,
    walk_dicts,
    clip,
)

from services.mcp_client import McpConnection
from utils import redact


class YouTubeService(BaseResourceService):

    server = "youtube"
    keywords = ("youtube", "video")
    id_prefix = "yt"

    def make_query(self, topic: str) -> str:
        if "tutorial" not in topic.lower():
            return f"{topic} tutorial for beginners"
        return topic

    @staticmethod
    def unpack(result):
        """Extract nested records from MCP responses."""

        records = []

        def visit(obj, depth=0):
            if depth > 20:
                return

            if isinstance(obj, dict):
                records.append(obj)

                for value in obj.values():
                    visit(value, depth + 1)

            elif isinstance(obj, list):
                for value in obj:
                    visit(value, depth + 1)

            elif isinstance(obj, str):
                value = obj.strip()

                if value.startswith(("{", "[")):
                    try:
                        visit(json.loads(value), depth + 1)
                    except json.JSONDecodeError:
                        pass

        for block in parse_json_blocks(result_text(result)):
            visit(block)

        return records

    async def _fetch_async(
        self, settings, topic, log, max_results, res
    ):

        query = self.make_query(topic)

        async with McpConnection(
            self.server,
            settings.url_for(self.server),
            settings.composio_api_key,
            settings.mcp_timeout,
            log,
        ) as conn:

            res.status = "connected"

            # STEP 1: Discover MCP meta-tools

            tools = await conn.discover_tools()

            res.tools_discovered = [
                tool.name for tool in tools
            ]

            res.read_only_tools = [
                tool.name
                for tool in tools
                if tool.read_only
            ]

            if not any(name.startswith("COMPOSIO_") for name in res.tools_discovered):
                # Standard MCP server: use the original direct-tool workflow.
                # Exit this connection before opening the base-service connection.
                direct_server = True
            else:
                direct_server = False

            if not direct_server:
                return await self._fetch_router(conn, query, max_results, res)

        return await super()._fetch_async(settings, topic, log, max_results, res)

    async def _fetch_router(self, conn, query, max_results, res):
        required_tools = {
            "COMPOSIO_SEARCH_TOOLS",
            "COMPOSIO_MULTI_EXECUTE_TOOL",
        }

        missing_tools = required_tools - set(
            res.tools_discovered
        )

        if missing_tools:
            res.status = "failed"
            res.error = (
                "Missing MCP tools: "
                + ", ".join(sorted(missing_tools))
            )
            return res

        # STEP 2: Discover actual YouTube search action

        search_result = await conn.call_tool(
            "COMPOSIO_SEARCH_TOOLS",
            {
                "queries": [
                    {
                        "use_case": (
                            "Search YouTube public educational "
                            "videos by keyword and return video "
                            "IDs, titles and descriptions"
                        )
                    }
                ],
                "session": {
                    "generate_id": True
                },
                "search_strategy": "tool_search",
            },
        )

        records = self.unpack(search_result)

        data = next((d for d in records if isinstance(d.get("tool_schemas"), dict) and isinstance(d.get("session"), dict)), {})
        session_id = data.get("session", {}).get("id")
        if not isinstance(session_id, str) or not session_id:
            res.status, res.error = "failed", "Composio workflow session ID missing."
            return res
        context = {"session_id": session_id}
        active = any(
            str(item.get("toolkit", "")).lower() == "youtube"
            and item.get("has_active_connection") is True
            for item in data.get("toolkit_connection_statuses", [])
            if isinstance(item, dict)
        )
        if not active:
            res.status, res.error = "auth_failed", "YouTube connection is not active."
            return res
        schemas = data["tool_schemas"]
        candidates = [slug for slug in schemas if slug == "YOUTUBE_SEARCH_YOU_TUBE"]
        last_error = "No supported YouTube search action discovered."
        for slug in candidates:
            schema = schemas[slug].get("input_schema")
            if not isinstance(schema, dict):
                last_error = "Full YouTube search schema missing."
                continue

            # STEP 5: Build valid search arguments

            props = schema.get("properties", {})
            required = schema.get("required", [])

            args = {}
            query_added = False

            for key, prop in props.items():

                name = re.sub(
                    r"[^a-z0-9]",
                    "",
                    key.lower(),
                )

                if name in (
                    "q",
                    "query",
                    "searchquery",
                    "keyword",
                    "keywords",
                    "searchterm",
                ):
                    args[key] = (
                        [query]
                        if prop.get("type") == "array"
                        else query
                    )
                    query_added = True

                elif name in (
                    "maxresults",
                    "limit",
                    "count",
                    "pagesize",
                    "numresults",
                ):
                    limit = prop.get("maximum", 50)

                    if not isinstance(limit, (int, float)):
                        limit = 50

                    args[key] = int(
                        min(max_results, limit)
                    )

                elif name == "type":
                    args[key] = (
                        ["video"]
                        if prop.get("type") == "array"
                        else "video"
                    )

                elif name == "part":
                    args[key] = (
                        ["snippet"]
                        if prop.get("type") == "array"
                        else "snippet"
                    )

                elif key in required and "default" in prop:
                    args[key] = prop["default"]

            if not query_added:
                last_error = (
                    f"No supported query field in {slug}"
                )
                continue

            missing = [
                key
                for key in required
                if key not in args
            ]

            if missing:
                last_error = (
                    "Unsupported required fields: "
                    + ", ".join(missing)
                )
                continue

            try:
                jsonschema.validate(
                    instance=args,
                    schema=schema,
                )

            except jsonschema.ValidationError as exc:
                last_error = (
                    f"Invalid search arguments: "
                    f"{exc.message}"
                )
                continue

            # STEP 6: Execute actual YouTube search

            result = await conn.call_tool(
                "COMPOSIO_MULTI_EXECUTE_TOOL",
                {
                    "tools": [
                        {
                            "tool_slug": slug,
                            "arguments": args,
                        }
                    ],
                    "sync_response_to_workbench": False,
                    "thought": (
                        "Retrieve educational YouTube videos."
                    ),
                    "current_step": "SEARCHING_YOUTUBE",
                    "current_step_metric": "0/1",
                    **context,
                },
            )

            res.executed_tool = slug

            res.raw_preview = redact(
                clip(result_text(result), 400)
            )

            if (
                getattr(result, "isError", False)
                or getattr(result, "is_error", False)
            ):
                res.status = "failed"
                res.error = "Composio tool execution failed."
                return res

            # STEP 7: Parse real YouTube resources

            result_records = self.unpack(result)
            if any(d.get("successful") is False or d.get("success") is False for d in result_records):
                res.status, res.error = "failed", "Composio reported an unsuccessful execution."
                return res

            items = self.normalize(result_records)

            unique = []
            seen = set()

            for item in items:

                url = item.get("url")

                if url and url not in seen:
                    seen.add(url)
                    unique.append(item)

            res.resources = unique[:max_results]

            for index, item in enumerate(
                res.resources, start=1
            ):
                item["id"] = f"yt{index}"

            if res.resources:
                res.status = "ok"
                res.error = ""
                return res

            res.status = "empty"
            res.error = (
                "YouTube search executed but returned "
                "no parseable video resources."
            )
            return res

        res.status = "failed"

        res.error = (
            last_error
            or "No valid YouTube search action could be executed."
        )

        return res

    def normalize(self, records):

        """Convert genuine YouTube results into app resources."""

        out = []

        for record in records:

            if not isinstance(record, dict):
                continue

            snippet = record.get("snippet")

            if not isinstance(snippet, dict):
                snippet = {}

            id_value = record.get("id")

            resource_id = snippet.get("resourceId")

            if not isinstance(resource_id, dict):
                resource_id = {}

            video_id = (
                record.get("videoId")
                or record.get("video_id")
                or (
                    id_value.get("videoId")
                    if isinstance(id_value, dict)
                    else None
                )
                or resource_id.get("videoId")
            )

            url = (
                record.get("url")
                or record.get("link")
                or record.get("video_url")
                or ""
            )

            if not isinstance(url, str):
                url = ""

            if (
                not video_id
                and isinstance(id_value, str)
                and len(id_value) == 11
                and not url
            ):
                if (
                    str(record.get("kind", "")).endswith("video")
                    or snippet
                ):
                    video_id = id_value

            if not url and isinstance(video_id, str):

                if re.fullmatch(
                    r"[A-Za-z0-9_-]+", video_id
                ):
                    url = (
                        "https://www.youtube.com/watch?v="
                        + video_id
                    )

            from urllib.parse import urlparse

            parsed = urlparse(url)

            if parsed.scheme not in ("http", "https"):
                continue

            host = parsed.hostname or ""

            if not (
                host == "youtube.com"
                or host.endswith(".youtube.com")
                or host == "youtu.be"
            ):
                continue

            title = (
                record.get("title")
                or snippet.get("title")
            )

            if not title:
                continue

            description = (
                record.get("description")
                or snippet.get("description")
                or ""
            )

            channel = (
                record.get("channelTitle")
                or record.get("channel")
                or snippet.get("channelTitle")
                or ""
            )

            resource = make_resource(
                "youtube",
                title,
                url,
                description,
                {
                    "channel": channel
                },
            )

            if resource.get("url"):
                out.append(resource)

        return out
