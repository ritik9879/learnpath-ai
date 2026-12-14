
"""Notion MCP service with live Composio and direct MCP support."""

import json

from services.base_service import (
    BaseResourceService,
    ServiceResult,
    make_resource,
    result_text,
    parse_json_blocks,
    clip,
)

from services.mcp_client import McpConnection
from utils import redact


def _title_from_properties(props: dict) -> str:
    """Extract the title from Notion page properties."""

    for value in (props or {}).values():

        if isinstance(value, dict) and value.get("type") == "title":

            return "".join(
                item.get("plain_text", "")
                for item in value.get("title", [])
                if isinstance(item, dict)
            )

    return ""


def _parse_response(result):
    """Parse the actual Composio MCP response."""

    text = result_text(result)

    try:
        data = json.loads(text)

        if isinstance(data, dict):
            return data

    except json.JSONDecodeError:

        for block in parse_json_blocks(text):

            if isinstance(block, dict) and "successful" in block:
                return block

    raise ValueError("Invalid Composio response")


class NotionService(BaseResourceService):

    server = "notion"
    keywords = ("notion", "page")
    id_prefix = "nt"

    def normalize(self, records):
        """Convert real Notion pages into learning resources."""

        resources = []

        for record in records:

            if not isinstance(record, dict):
                continue

            url = (
                record.get("url")
                or record.get("public_url")
                or ""
            )

            title = (
                record.get("title")
                if isinstance(record.get("title"), str)
                else ""
            )

            if not title and isinstance(
                record.get("properties"), dict
            ):
                title = _title_from_properties(
                    record["properties"]
                )

            if not title and isinstance(
                record.get("title"), list
            ):
                title = "".join(
                    item.get("plain_text", "")
                    for item in record["title"]
                    if isinstance(item, dict)
                )

            if not title or not url:
                continue

            resources.append(
                make_resource(
                    "notion",
                    title,
                    url,
                    "",
                    {
                        "type": record.get("object", "page"),
                        "page_id": record.get("id", ""),
                        "last_edited": record.get(
                            "last_edited_time", ""
                        )
                    }
                )
            )

        return resources

    async def _fetch_async(
        self,
        settings,
        topic,
        log,
        max_results,
        res: ServiceResult
    ) -> ServiceResult:

        query = self.make_query(topic)

        # STEP 1: Connect and discover available MCP tools

        async with McpConnection(
            self.server,
            settings.url_for(self.server),
            settings.composio_api_key,
            settings.mcp_timeout,
            log
        ) as conn:

            res.status = "connected"

            tools = await conn.discover_tools()

            res.tools_discovered = [
                tool.name for tool in tools
            ]

            res.read_only_tools = [
                tool.name for tool in tools
                if tool.read_only
            ]

            required_tools = {
                "COMPOSIO_SEARCH_TOOLS",
                "COMPOSIO_MULTI_EXECUTE_TOOL"
            }

            # Detect whether this is a Composio Tool Router
            # or a standard direct MCP server.

            is_composio = required_tools.issubset(
                set(res.tools_discovered)
            )

            if is_composio:

                # STEP 2: Discover actual Notion search tool

                discovery = await conn.call_tool(
                    "COMPOSIO_SEARCH_TOOLS",
                    {
                        "queries": [
                            {
                                "use_case": (
                                    "Search Notion pages by title "
                                    "using read-only access"
                                ),
                                "known_fields": f"page title: {query}"
                            }
                        ],
                        "session": {
                            "generate_id": True
                        },
                        "search_strategy": "tool_search"
                    }
                )

                discovery_data = _parse_response(discovery)

                if not discovery_data.get("successful"):

                    res.status = "failed"
                    res.error = "Notion tool discovery failed."

                    return res

                data = discovery_data.get("data", {})

                session_id = data.get(
                    "session", {}
                ).get("id")

                schemas = data.get("tool_schemas", {})

                tool_slug = "NOTION_SEARCH_NOTION_PAGE"

                if not session_id or tool_slug not in schemas:

                    res.status = "failed"

                    res.error = (
                        "Notion search tool or session ID not found."
                    )

                    return res

                # STEP 3: Execute actual Notion search

                execution = await conn.call_tool(
                    "COMPOSIO_MULTI_EXECUTE_TOOL",
                    {
                        "tools": [
                            {
                                "tool_slug": tool_slug,
                                "arguments": {
                                    "query": query,
                                    "page_size": max(
                                        1, min(max_results, 100)
                                    ),
                                    "filter_value": "page",
                                    "filter_property": "object"
                                }
                            }
                        ],
                        "session_id": session_id,
                        "sync_response_to_workbench": False
                    }
                )

                res.executed_tool = tool_slug

                res.raw_preview = redact(
                    clip(result_text(execution), 400)
                )

                execution_data = _parse_response(execution)

                if not execution_data.get("successful"):

                    res.status = "failed"
                    res.error = "Notion search execution failed."

                    return res

                # STEP 4: Extract real Notion pages

                records = []
                successful_calls = 0

                for item in execution_data.get(
                    "data", {}
                ).get("results", []):

                    response = item.get("response", {})

                    if not response.get("successful"):
                        continue

                    successful_calls += 1

                    pages = response.get(
                        "data", {}
                    ).get("results", [])

                    records.extend(
                        page for page in pages
                        if isinstance(page, dict)
                        and page.get("object") == "page"
                        and not page.get("archived")
                        and not page.get("is_archived")
                        and not page.get("in_trash")
                    )

                if successful_calls == 0:

                    res.status = "failed"

                    res.error = (
                        "No successful Notion search response."
                    )

                    return res

                # STEP 5: Normalize and remove duplicates

                items = self.normalize(records)

                seen = set()
                unique = []

                for item in items:

                    key = item.get("url") or item["title"]

                    if key not in seen:

                        seen.add(key)
                        unique.append(item)

                res.resources = unique[:max_results]

                for index, item in enumerate(
                    res.resources, start=1
                ):
                    item["id"] = f"{self.id_prefix}{index}"

                res.status = (
                    "ok" if res.resources else "empty"
                )

                if not res.resources:

                    res.error = "No matching Notion pages found."

                return res

        # STEP 6: Direct MCP fallback
        #
        # Used when the server exposes standard MCP tools
        # instead of Composio Tool Router meta tools.
        #
        # The previous connection is closed before the
        # base service opens its own connection.

        return await super()._fetch_async(
            settings,
            topic,
            log,
            max_results,
            res
        )
