
"""Google Drive MCP service with read-only Composio Tool Router."""

import json
import jsonschema

from services.base_service import (
    BaseResourceService,
    make_resource,
    result_text,
    parse_json_blocks,
    clip,
)

from services.mcp_client import McpConnection, McpError
from utils import redact


def decode_result(result):
    structured = (
        getattr(result, "structured_content", None)
        or getattr(result, "structuredContent", None)
    )

    if isinstance(structured, dict):
        return structured

    for block in parse_json_blocks(result_text(result)):
        if isinstance(block, dict):
            return block

    raise McpError("No valid JSON response received")


class DriveService(BaseResourceService):

    server = "drive"
    keywords = ("drive", "file", "document", "google")
    id_prefix = "gd"

    async def _fetch_async(
        self, settings, topic, log, max_results, res
    ):
        """Support both direct MCP and Composio Tool Router."""

        async with McpConnection(
            self.server,
            settings.url_for(self.server),
            settings.composio_api_key,
            settings.mcp_timeout,
            log,
        ) as conn:

            tools = await conn.discover_tools()

            router_mode = any(
                tool.name.startswith("COMPOSIO_")
                for tool in tools
            )

        if router_mode:
            return await self._fetch_router(
                settings, topic, log, max_results, res
            )

        # Standard MCP server: use direct tool execution.
        return await super()._fetch_async(
            settings, topic, log, max_results, res
        )

    async def _fetch_router(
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

            # STEP 1: Discover MCP tools
            tools = await conn.discover_tools()

            res.tools_discovered = [
                t.name for t in tools
            ]

            res.read_only_tools = [
                t.name for t in tools if t.read_only
            ]

            required_tools = {
                "COMPOSIO_SEARCH_TOOLS",
                "COMPOSIO_MULTI_EXECUTE_TOOL",
            }

            if not required_tools.issubset(
                set(res.read_only_tools)
            ):
                res.status = "failed"
                res.error = (
                    "Required read-only Tool Router "
                    "tools are unavailable."
                )
                return res

            # STEP 2: Discover Google Drive search tool
            search_result = await conn.call_tool(
                "COMPOSIO_SEARCH_TOOLS",
                {
                    "queries": [
                        {
                            "use_case": (
                                "Search existing Google Drive "
                                "files by filename using "
                                "read-only access"
                            ),
                            "known_fields": (
                                f"topic: {query}"
                            ),
                        }
                    ],
                    "session": {
                        "generate_id": True
                    },
                    "search_strategy": "tool_search",
                },
            )

            search = decode_result(search_result)

            if search.get("successful") is not True:
                res.status = "failed"
                res.error = "Drive tool discovery failed."
                return res

            data = search.get("data", {})

            # STEP 3: Verify account connection
            active = any(
                item.get("toolkit", "").lower()
                == "googledrive"
                and item.get("has_active_connection")
                is True
                for item in data.get(
                    "toolkit_connection_statuses", []
                )
            )

            if not active:
                res.status = "auth_failed"
                res.error = (
                    "Google Drive account is not active."
                )
                return res

            # STEP 4: Verify discovered read-only tool
            slug = "GOOGLEDRIVE_FIND_FILE"

            schemas = data.get("tool_schemas", {})

            if slug not in schemas:
                res.status = "failed"
                res.error = (
                    "Google Drive search tool "
                    "was not discovered."
                )
                return res

            schema = schemas[slug].get("input_schema")

            session_id = data.get(
                "session", {}
            ).get("id")

            if not schema or not session_id:
                res.status = "failed"
                res.error = (
                    "Tool schema or session ID missing."
                )
                return res

            # STEP 5: Prepare safe Drive search query
            def escape_query(value):
                return (
                    value.replace("\\", "\\\\")
                    .replace("'", "\\'")
                )

            terms = list(dict.fromkeys([
                query.strip(),
                query.strip().lower(),
                query.strip().title(),
            ]))

            conditions = [
                f"name contains '{escape_query(term)}'"
                for term in terms if term
            ]

            if not conditions:
                res.status = "empty"
                res.error = "Learning topic is empty."
                return res

            drive_query = (
                "trashed = false and ("
                + " or ".join(conditions)
                + ")"
            )

            arguments = {
                "q": drive_query,
                "pageSize": max(
                    1, min(max_results, 100)
                ),
                "fields": (
                    "nextPageToken,"
                    "files(id,name,mimeType,"
                    "webViewLink,description,modifiedTime)"
                ),
            }

            # Validate against actual discovered schema
            jsonschema.validate(arguments, schema)

            # STEP 6: Execute real Google Drive search
            result = await conn.call_tool(
                "COMPOSIO_MULTI_EXECUTE_TOOL",
                {
                    "tools": [
                        {
                            "tool_slug": slug,
                            "arguments": arguments,
                        }
                    ],
                    "sync_response_to_workbench": False,
                    "session_id": session_id,
                    "thought": (
                        "Retrieve relevant learning "
                        "resources from Google Drive"
                    ),
                    "current_step": "SEARCHING_FILES",
                    "current_step_metric": "0/1",
                },
            )

            response = decode_result(result)

            res.executed_tool = slug

            res.raw_preview = redact(
                clip(json.dumps(response), 400)
            )

            # STEP 7: Validate execution response
            if response.get("successful") is not True:
                res.status = "failed"
                res.error = "Google Drive search failed."
                return res

            execution_data = response.get("data", {})

            records = []
            successful_search = False

            for item in execution_data.get(
                "results", []
            ):

                if item.get("tool_slug") != slug:
                    continue

                tool_response = item.get(
                    "response", {}
                )

                if tool_response.get(
                    "successful"
                ) is not True:
                    continue

                successful_search = True

                files = tool_response.get(
                    "data", {}
                ).get("files", [])

                records.extend(
                    f for f in files
                    if isinstance(f, dict)
                )

            if not successful_search:
                res.status = "failed"
                res.error = (
                    "Google Drive tool execution failed."
                )
                return res

            # STEP 8: Normalize real resources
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
                res.resources, 1
            ):
                item["id"] = (
                    f"{self.id_prefix}{index}"
                )

            res.status = (
                "ok" if res.resources else "empty"
            )

            if not res.resources:
                res.error = (
                    "No matching Google Drive "
                    "resources found."
                )

            return res

    def normalize(self, records):

        out = []

        for r in records:

            name = r.get("name") or r.get("title")
            fid = r.get("id") or r.get("fileId")

            mime = (
                r.get("mimeType")
                or r.get("mime_type")
                or ""
            )

            url = (
                r.get("webViewLink")
                or r.get("display_url")
                or r.get("url")
                or r.get("alternateLink")
                or ""
            )

            if not name or not (
                url or (fid and mime)
            ):
                continue

            is_folder = (
                mime
                == "application/vnd.google-apps.folder"
            )

            if not url and fid:

                if is_folder:
                    url = (
                        "https://drive.google.com/"
                        f"drive/folders/{fid}"
                    )
                else:
                    url = (
                        "https://drive.google.com/"
                        f"file/d/{fid}/view"
                    )

            out.append(
                make_resource(
                    "drive",
                    name,
                    url,
                    r.get("description") or "",
                    {
                        "type": mime,
                        "modified": (
                            r.get("modifiedTime")
                            or r.get("modified_time")
                            or ""
                        ),
                        "is_folder": is_folder,
                    },
                )
            )

        return out
