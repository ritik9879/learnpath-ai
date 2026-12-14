"""Configuration: environment variables (.env) with optional UI overrides.

Secrets are never hardcoded. `mask()` is used whenever a value might be shown.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field, replace
from typing import Mapping, Optional

from dotenv import load_dotenv

# Default chosen from Google's deprecation page (Dec 2026): the reference repo's
# `gemini-2.5-flash` is deprecated. Override with GEMINI_MODEL or the sidebar.
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash"
DEFAULT_MCP_TIMEOUT = 30.0

SERVERS = ("youtube", "drive", "notion")


def mask(value: Optional[str], keep: int = 4) -> str:
    """Return a safe representation of a secret."""
    if not value:
        return "(not set)"
    if len(value) <= keep * 2:
        return "*" * len(value)
    return f"{value[:keep]}…{value[-2:]} (hidden)"


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = ""
    gemini_model: str = DEFAULT_GEMINI_MODEL
    composio_api_key: str = ""
    youtube_mcp_url: str = ""
    drive_mcp_url: str = ""
    notion_mcp_url: str = ""
    mcp_timeout: float = DEFAULT_MCP_TIMEOUT

    def url_for(self, server: str) -> str:
        return {"youtube": self.youtube_mcp_url, "drive": self.drive_mcp_url,
                "notion": self.notion_mcp_url}[server]

    def configured_servers(self) -> list[str]:
        return [s for s in SERVERS if self.url_for(s)]

    def with_overrides(self, **kw: str) -> "Settings":
        """Apply non-empty UI overrides on top of env values."""
        clean = {k: v.strip() if isinstance(v, str) else v
                 for k, v in kw.items() if v not in (None, "")}
        return replace(self, **clean)

    def __repr__(self) -> str:  # never leak secrets via repr/logging
        return (f"Settings(model={self.gemini_model!r}, gemini_key={mask(self.gemini_api_key)}, "
                f"composio_key={mask(self.composio_api_key)}, servers={self.configured_servers()})")


def load_settings(env: Optional[Mapping[str, str]] = None, load_dotenv_file: bool = True) -> Settings:
    if env is None:
        if load_dotenv_file:
            load_dotenv(override=False)
        env = os.environ
    try:
        timeout = float(env.get("MCP_TIMEOUT_SECONDS", "") or DEFAULT_MCP_TIMEOUT)
    except ValueError:
        timeout = DEFAULT_MCP_TIMEOUT
    g = lambda k: (env.get(k) or "").strip()  # noqa: E731
    return Settings(
        gemini_api_key=g("GEMINI_API_KEY"),
        gemini_model=g("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL,
        composio_api_key=g("COMPOSIO_API_KEY"),
        youtube_mcp_url=g("YOUTUBE_MCP_URL"),
        drive_mcp_url=g("GOOGLE_DRIVE_MCP_URL"),
        notion_mcp_url=g("NOTION_MCP_URL"),
        mcp_timeout=timeout,
    )
