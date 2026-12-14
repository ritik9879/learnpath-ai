"""App startup + end-to-end. E2E uses the LOCAL synthetic MCP server and a MOCKED Gemini."""
import json
import os

import pytest
from streamlit.testing.v1 import AppTest

from config import Settings
from services.gemini_service import GeminiService
from services.pipeline import NoMcpConfigured, generate_learning_path
from utils import validate_request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_streamlit_app_starts_and_all_pages_render():  # requirement 14
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=30).run()
    assert not at.exception
    for page in at.sidebar.radio[0].options:
        at.sidebar.radio[0].set_value(page).run()
        assert not at.exception, page


def test_ui_validation_errors_shown():
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=30).run()
    at.sidebar.radio[0].set_value("Generate Learning Path").run()
    at.button(key="btn_generate").click().run()
    assert any("learning goal" in e.value.lower() for e in at.error)


def test_ui_missing_keys_reported_without_crash(monkeypatch):
    for k in ("GEMINI_API_KEY", "YOUTUBE_MCP_URL", "GOOGLE_DRIVE_MCP_URL", "NOTION_MCP_URL"):
        monkeypatch.setenv(k, "")
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=30).run()
    at.sidebar.radio[0].set_value("Generate Learning Path").run()
    at.text_input(key="in_goal").set_value("Learn Python basics in 5 days")
    at.button(key="btn_generate").click().run()
    assert not at.exception and at.error  # clear error (no Gemini key / no MCP URL)


def _mock_gemini(days):
    def gen(prompt):
        ids = [l for l in prompt.split('"id": "')[1:2]]
        rid = ids[0].split('"')[0] if ids else None
        return json.dumps({"title": "Mock", "summary": "", "objectives": ["o"], "outcomes": ["x"],
                           "final_project": {"title": "P", "description": "d"},
                           "days": [{"day": i, "title": f"T{i}", "topics": ["t"], "estimated_hours": 1, "tasks": ["a"],
                                     "practice_exercise": "p", "milestone": "m", "resource_ids": [rid] if rid else []}
                                    for i in range(1, days + 1)]})
    return GeminiService("", "mock", generate_fn=gen)


@pytest.mark.mocked
@pytest.mark.local_mcp
def test_end_to_end_workflow(local_mcp_url):  # requirement 15
    s = Settings(youtube_mcp_url=local_mcp_url, drive_mcp_url=local_mcp_url, notion_mcp_url=local_mcp_url)
    req = validate_request("I want to learn Python basics in 5 days", days=5)
    steps = []
    r = generate_learning_path(s, req, gemini=_mock_gemini(5), progress=steps.append)
    assert len(r.roadmap["days"]) == 5 and len(r.resources) == 5
    assert {x.status for x in r.service_results.values()} == {"ok"}
    assert any(e.action == "call_tool" and e.ok for e in r.log) and len(steps) >= 3
    linked = {rid for d in r.roadmap["days"] for rid in d["resource_ids"]}
    assert linked and linked <= {x["id"] for x in r.resources}
    # regenerate reuses real retrieved resources without new MCP calls
    n = len(r.log)
    r2 = generate_learning_path(s, req, gemini=_mock_gemini(5), log=r.log, cached=(r.resources, r.service_results))
    assert len(r2.log) == n


def test_no_mcp_configured_is_an_error_not_a_simulation():
    req = validate_request("Learn SQL in 7 days", days=7)
    with pytest.raises(NoMcpConfigured):
        generate_learning_path(Settings(), req, gemini=_mock_gemini(7))
