"""Real MCP client built on the official `mcp` Python SDK (Streamable HTTP).

Responsibilities
* connect (with timeout) and classify failures (auth / timeout / connection)
* discover tools dynamically (`tools/list`)
* validate tool arguments against each tool's JSON Schema before calling
* execute real tool calls and record an execution log (duration, success)
* block write-capable tools unless `allow_write=True` (read-only by default)

Nothing here fabricates results: every log row corresponds to a real network call.
"""
from __future__ import annotations

import asyncio
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Optional

import anyio
import httpx2
import jsonschema
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from utils import redact, safe_endpoint

WRITE_HINTS = ("create", "delete", "remove", "update", "insert", "write", "modify", "add_", "_add",
               "upload", "share", "send", "post", "patch", "move", "trash", "archive", "append", "edit")


class McpError(Exception):
    kind = "error"


class McpAuthError(McpError):
    kind = "auth"


class McpTimeoutError(McpError):
    kind = "timeout"


class McpConnectionError(McpError):
    kind = "connection"


class McpValidationError(McpError):
    kind = "validation"


class McpWriteBlocked(McpError):
    kind = "write_blocked"


def is_write_tool(name: str, description: str = "", annotations: Any = None) -> bool:
    """Heuristic + MCP annotations (readOnlyHint / destructiveHint) to spot write tools."""
    if annotations is not None:
        ro = getattr(annotations, "readOnlyHint", None)
        if getattr(annotations, "destructiveHint", None) is True or ro is False:
            return True
        if ro is True:
            return False
    n = name.lower()
    return any(h in n for h in WRITE_HINTS)


@dataclass
class ToolInfo:
    name: str
    description: str
    input_schema: dict
    read_only: bool


@dataclass
class LogEntry:
    server: str
    action: str          # connect | list_tools | call_tool
    target: str          # tool name or endpoint host
    ok: bool
    duration_s: float
    detail: str = ""
    timestamp: float = field(default_factory=time.time)


def _is_cancel(exc: BaseException) -> bool:
    return isinstance(exc, asyncio.CancelledError) or type(exc).__name__ == "CancelledError"


def classify_exception(exc: BaseException) -> McpError:
    """Map low-level exceptions to a user-meaningful McpError subclass."""
    if isinstance(exc, McpError):
        return exc
    # unwrap ExceptionGroup (anyio task groups)
    inner = getattr(exc, "exceptions", None)
    if inner:
        return classify_exception(inner[0])
    text = f"{type(exc).__name__}: {exc}"
    low = text.lower()
    if "connecterror" in low or "connection attempts failed" in low or "connection refused" in low or "name or service not known" in low or "nodename nor servname" in low:
        return McpConnectionError("Could not reach the MCP server (connection refused / DNS / network). Check the URL and your internet.")
    status = getattr(getattr(exc, "response", None), "status_code", None)
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError)) or "timeout" in low or "timed out" in low:
        return McpTimeoutError("Connection timed out.")
    if status in (401, 403) or "401" in low or "403" in low or "unauthorized" in low or "forbidden" in low:
        return McpAuthError("Authentication failed (HTTP 401/403). Check your Composio key / MCP URL and that the app is authorized.")
    if status == 404 or "404" in low:
        return McpConnectionError("MCP endpoint not found (HTTP 404). Check the MCP URL.")
    return McpConnectionError(redact(f"Could not connect: {type(exc).__name__}: {exc}")[:300])


class McpConnection:
    """One authenticated MCP server connection (used as an async context manager)."""

    def __init__(self, server: str, url: str, composio_api_key: str = "", timeout: float = 30.0,
                 log: Optional[list] = None, allow_write: bool = False):
        self.server, self.url, self.timeout = server, url, timeout
        self.allow_write = allow_write
        self.log: list[LogEntry] = log if log is not None else []
        self._headers = {}
        if composio_api_key:
            # Match the authentication header used in the successful direct test.
            self._headers = {"x-api-key": composio_api_key}
        self._tools: dict[str, ToolInfo] = {}
        self._session: Optional[ClientSession] = None
        self._cms: list = []

    # -- lifecycle --
    async def __aenter__(self) -> "McpConnection":
        t0 = time.perf_counter()
        try:
            http = httpx2.AsyncClient(headers=self._headers, timeout=self.timeout, follow_redirects=False)
            self._cms.append(http)
            await http.__aenter__()
            transport = streamable_http_client(self.url, http_client=http)
            streams = await transport.__aenter__()
            self._cms.append(transport)
            read, write = streams[0], streams[1]
            session = ClientSession(read, write)
            await session.__aenter__()
            self._cms.append(session)
            with anyio.fail_after(self.timeout):
                await session.initialize()
            self._session = session
            self.log.append(LogEntry(self.server, "connect", safe_endpoint(self.url), True, time.perf_counter() - t0))
            return self
        except BaseException as exc:  # noqa: BLE001
            # The SDK's background task usually holds the *real* error (e.g. ConnectError) and only
            # surfaces it when the transport closes, so prefer that over a bare CancelledError.
            closing_exc = await self._close()
            real = closing_exc if (closing_exc is not None and _is_cancel(exc)) else exc
            err = classify_exception(real)
            self.log.append(LogEntry(self.server, "connect", safe_endpoint(self.url), False,
                                     time.perf_counter() - t0, f"{err.kind}: {err}"))
            raise err from None

    async def _close(self) -> Optional[BaseException]:
        first: Optional[BaseException] = None
        for cm in reversed(self._cms):
            try:
                await cm.__aexit__(None, None, None)
            except BaseException as e:  # noqa: BLE001
                if first is None and not _is_cancel(e):
                    first = e
        self._cms.clear()
        self._session = None
        return first

    async def __aexit__(self, *exc) -> None:
        await self._close()

    # -- discovery --
    async def discover_tools(self) -> list[ToolInfo]:
        assert self._session, "not connected"
        t0 = time.perf_counter()
        try:
            tools: list[ToolInfo] = []
            cursor = None
            while True:
                params = None
                if cursor:
                    from mcp import types
                    params = types.PaginatedRequestParams(cursor=cursor)
                with anyio.fail_after(self.timeout):
                    res = await self._session.list_tools(params=params)
                for t in res.tools:
                    tools.append(ToolInfo(t.name, t.description or "", dict(getattr(t, "input_schema", None) or getattr(t, "inputSchema", None) or {}),
                                          not is_write_tool(t.name, t.description or "", getattr(t, "annotations", None))))
                cursor = getattr(res, "next_cursor", None) or getattr(res, "nextCursor", None)
                if not cursor:
                    break
            self._tools = {t.name: t for t in tools}
            self.log.append(LogEntry(self.server, "list_tools", f"{len(tools)} tools", True, time.perf_counter() - t0))
            return tools
        except BaseException as exc:  # noqa: BLE001
            err = classify_exception(exc)
            self.log.append(LogEntry(self.server, "list_tools", "tools/list", False, time.perf_counter() - t0, f"{err.kind}: {err}"))
            raise err from None

    @property
    def tools(self) -> dict[str, ToolInfo]:
        return self._tools

    # -- execution --
    def validate_arguments(self, tool_name: str, arguments: dict) -> None:
        tool = self._tools.get(tool_name)
        if tool is None:
            raise McpValidationError(f"Unknown tool '{tool_name}' (not discovered on this server).")
        try:
            jsonschema.validate(arguments, tool.input_schema or {"type": "object"})
        except jsonschema.ValidationError as e:
            raise McpValidationError(f"Invalid arguments for {tool_name}: {e.message}") from None
        except jsonschema.SchemaError:
            pass  # server published a malformed schema; do not block on it

    async def call_tool(self, tool_name: str, arguments: dict) -> Any:
        assert self._session, "not connected"
        t0 = time.perf_counter()
        try:
            tool = self._tools.get(tool_name)
            if tool is not None and not tool.read_only and not self.allow_write:
                raise McpWriteBlocked(f"Tool '{tool_name}' looks write-capable; blocked (read-only mode).")
            self.validate_arguments(tool_name, arguments)
            with anyio.fail_after(self.timeout):
                result = await self._session.call_tool(tool_name, arguments)
            if getattr(result, "is_error", None) or getattr(result, "isError", False):
                text = " ".join(getattr(c, "text", "") for c in result.content)[:300]
                low = text.lower()
                if "auth" in low or "401" in low or "403" in low or "connected account" in low:
                    raise McpAuthError(redact(f"Tool reported an authorization problem: {text}"))
                raise McpConnectionError(redact(f"Tool returned an error: {text}"))
            self.log.append(LogEntry(self.server, "call_tool", tool_name, True, time.perf_counter() - t0))
            return result
        except BaseException as exc:  # noqa: BLE001
            err = classify_exception(exc)
            self.log.append(LogEntry(self.server, "call_tool", tool_name, False, time.perf_counter() - t0, f"{err.kind}: {err}"))
            raise err from None


def run_async(coro):
    """Run a coroutine from sync code (Streamlit) in a private event loop/thread."""
    result: dict = {}

    def runner():
        try:
            result["v"] = asyncio.run(coro)
        except BaseException as e:  # noqa: BLE001
            result["e"] = e

    t = threading.Thread(target=runner, daemon=True)
    t.start()
    t.join()
    if "e" in result:
        raise result["e"]
    return result["v"]
