"""End-to-end orchestration: validate -> MCP retrieval -> Gemini -> roadmap."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

from config import Settings
from services.collector import collect_resources
from services.gemini_service import GeminiConfigError, GeminiService
from utils import LearningRequest


class NoMcpConfigured(Exception):
    pass


@dataclass
class PipelineResult:
    request: LearningRequest
    roadmap: dict
    resources: list
    service_results: dict
    log: list = field(default_factory=list)


def generate_learning_path(settings: Settings, req: LearningRequest, gemini: Optional[GeminiService] = None,
                           progress: Optional[Callable[[str], None]] = None, log: Optional[list] = None,
                           cached: Optional[tuple] = None) -> PipelineResult:
    """`cached=(resources, service_results)` lets 'Regenerate' reuse the real retrieved resources."""
    say = progress or (lambda m: None)
    log = log if log is not None else []
    active = [s for s in req.resource_types if settings.url_for(s)]
    if cached is None and not active:
        raise NoMcpConfigured("No MCP server URL is configured for the selected sources. Add at least one MCP URL in the sidebar or .env.")
    gemini = gemini or GeminiService(settings.gemini_api_key, settings.gemini_model)  # raises GeminiConfigError early
    if cached is not None:
        resources, results = cached
        say("Reusing previously retrieved MCP resources…")
    else:
        say("Connecting to MCP servers and discovering tools…")
        resources, results, log = collect_resources(settings, req.goal, active, log, progress)
    say(f"Retrieved {len(resources)} real resources. Asking Gemini to build your roadmap…")
    roadmap = gemini.generate_roadmap(req, resources)
    say("Roadmap ready.")
    return PipelineResult(req, roadmap, resources, results, log)
