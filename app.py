"""LearnPath AI — Streamlit dashboard (NxtWave MCP Mega Workshop, Learning Path Generator)."""
from __future__ import annotations

import time
from datetime import datetime

import streamlit as st

from components.dashboard import render_home
from components.progress import render_progress
from components.resources import render_resource_library
from components.roadmap import render_roadmap
from components.styles import CSS
from config import load_settings
from services.collector import check_server
from services.gemini_service import GeminiConfigError, GeminiError, GeminiService
from services.pipeline import NoMcpConfigured, generate_learning_path
from utils import LEARNING_STYLES, SKILL_LEVELS, ValidationError, redact, safe_endpoint, validate_request

st.set_page_config(page_title="LearnPath AI", page_icon="🎓", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)

ss = st.session_state
for k, v in {"roadmap": None, "resources": [], "service_results": {}, "mcp_log": [], "history": [], "request": None,
             "done_tasks": set(), "quiz": None, "server_checks": {}}.items():
    ss.setdefault(k, v)

env = load_settings()

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown("## 🎓 LearnPath AI")
    page = st.radio("Navigate", ["Home Dashboard", "Generate Learning Path", "Learning Roadmap", "Resource Library",
                                 "Progress Tracker", "MCP Activity Monitor", "Session History"], label_visibility="collapsed")
    st.divider()
    st.markdown("### Configuration")
    st.caption("Leave blank to use values from your `.env` file.")
    gem_key = st.text_input("Gemini API key", type="password", key="in_gem_key",
                            placeholder="loaded from .env" if env.gemini_api_key else "paste your key")
    model = st.text_input("Gemini model", value=env.gemini_model, key="in_model")
    comp_key = st.text_input("Composio API key", type="password", key="in_comp_key",
                             placeholder="loaded from .env" if env.composio_api_key else "optional / if required")
    with st.expander("MCP server URLs (secret)"):
        yt = st.text_input("YouTube MCP URL", type="password", key="in_yt", placeholder="from .env" if env.youtube_mcp_url else "")
        gd = st.text_input("Google Drive MCP URL", type="password", key="in_gd", placeholder="from .env" if env.drive_mcp_url else "")
        nt = st.text_input("Notion MCP URL", type="password", key="in_nt", placeholder="from .env" if env.notion_mcp_url else "")
settings = env.with_overrides(gemini_api_key=gem_key, gemini_model=model, composio_api_key=comp_key,
                              youtube_mcp_url=yt, drive_mcp_url=gd, notion_mcp_url=nt)
with st.sidebar:
    st.caption(f"Gemini key: {'✅ set' if settings.gemini_api_key else '❌ missing'}  ·  MCP URLs: {len(settings.configured_servers())}/3")


# ------------------------------------------------------------------ actions
def _store(result, push_history=True):
    ss.roadmap, ss.resources, ss.service_results, ss.request = result.roadmap, result.resources, result.service_results, result.request
    ss.mcp_log.extend(result.log if result.log is not ss.mcp_log else [])
    ss.done_tasks, ss.quiz = set(), None
    for k in [k for k in ss if str(k).startswith(("chk_", "quiz_"))]:
        del ss[k]
    if push_history:
        ss.history.append({"ts": datetime.now().strftime("%H:%M:%S"), "goal": result.request.goal, "roadmap": result.roadmap,
                           "resources": result.resources, "request": result.request, "service_results": result.service_results})


def run_generation(req, cached=None, status=None):
    def say(m):
        if status:
            status.write(m)
    return generate_learning_path(settings, req, progress=say, log=ss.mcp_log, cached=cached)


def regenerate():
    if not ss.request:
        return
    with st.spinner("Regenerating with Gemini (reusing retrieved resources)…"):
        try:
            _store(generate_learning_path(settings, ss.request, log=ss.mcp_log, cached=(ss.resources, ss.service_results)))
            st.rerun()
        except GeminiError as e:
            st.error(redact(str(e)))


def make_quiz(day):
    try:
        with st.spinner("Generating quiz…"):
            ss.quiz = GeminiService(settings.gemini_api_key, settings.gemini_model).generate_quiz(ss.roadmap, day)
    except GeminiError as e:
        st.error(redact(str(e)))


# ------------------------------------------------------------------ pages
if page == "Home Dashboard":
    render_home(settings, ss.history, ss.roadmap, ss.resources)

elif page == "Generate Learning Path":
    st.title("Generate Learning Path")
    st.caption("Example: “I want to learn Python basics in 5 days.”")
    goal = st.text_input("Learning goal", key="in_goal", placeholder="I want to learn Python basics in 5 days")
    c1, c2 = st.columns(2)
    level = c1.selectbox("Current skill level", SKILL_LEVELS, key="in_level")
    days = c2.number_input("Learning duration (days)", min_value=1, max_value=60, value=5, step=1, key="in_days")
    c3, c4 = st.columns(2)
    hours = c3.slider("Daily study hours", 0.5, 12.0, 2.0, 0.5, key="in_hours")
    style = c4.selectbox("Preferred learning style", LEARNING_STYLES, key="in_style")
    types = st.multiselect("Resource preferences", ["youtube", "drive", "notion"], default=["youtube", "drive", "notion"],
                           format_func={"youtube": "YouTube videos", "drive": "Google Drive documents", "notion": "Notion pages"}.get, key="in_types")
    go = st.button("Generate Learning Path", type="primary", key="btn_generate")
    if go:
        try:
            req = validate_request(goal, level, days, hours, style, types)
        except ValidationError as e:
            st.error(str(e))
        else:
            try:
                with st.status("Building your learning path…", expanded=True) as status:
                    result = run_generation(req, status=status)
                    status.update(label="Learning path ready", state="complete")
                _store(result)
                bad = {k: v for k, v in result.service_results.items() if v.status not in ("ok",)}
                for k, v in bad.items():
                    st.warning(f"{k.title()} MCP: {v.status.replace('_', ' ')} — {v.error}")
                st.success(f"Done! {len(result.resources)} real resources retrieved. Open **Learning Roadmap** in the sidebar.")
            except GeminiConfigError as e:
                st.error(str(e))
            except NoMcpConfigured as e:
                st.error(str(e))
            except GeminiError as e:
                st.error(redact(str(e)))
            except Exception as e:  # noqa: BLE001
                st.error(f"Unexpected error: {redact(f'{type(e).__name__}: {e}')[:300]}")

elif page == "Learning Roadmap":
    render_roadmap(ss.roadmap, ss.resources, ss.request, regenerate, make_quiz)

elif page == "Resource Library":
    render_resource_library(ss.resources, ss.service_results)

elif page == "Progress Tracker":
    render_progress(ss.roadmap)

elif page == "MCP Activity Monitor":
    st.title("MCP Activity Monitor")
    st.caption("Real data only: every row below is an actual network call made by this app. Credentials are never shown.")
    cols = st.columns(3)
    names = {"youtube": "YouTube", "drive": "Google Drive", "notion": "Notion"}
    for col, srv in zip(cols, names):
        with col:
            st.markdown(f"#### {names[srv]}")
            st.caption(f"Endpoint: {safe_endpoint(settings.url_for(srv)) if settings.url_for(srv) else 'not configured'}")
            if st.button("Test connection", key=f"test_{srv}", disabled=not settings.url_for(srv)):
                with st.spinner("Connecting…"):
                    ss.server_checks[srv] = check_server(settings, srv, ss.mcp_log)
            chk = ss.server_checks.get(srv) or ss.service_results.get(srv)
            if chk is None:
                st.markdown("<span class='lp-mute'>Status: not tested yet</span>", unsafe_allow_html=True)
            else:
                good = chk.status in ("connected", "ok", "empty")
                st.markdown(f"Status: <span class='{'lp-ok' if good else 'lp-bad'}'>{chk.status.replace('_', ' ')}</span>", unsafe_allow_html=True)
                if chk.error:
                    st.caption(chk.error)
                st.write(f"Tools discovered: **{len(chk.tools_discovered)}** (read-only: {len(chk.read_only_tools)})")
                if chk.executed_tool:
                    st.write(f"Executed tool: `{chk.executed_tool}`")
                st.write(f"Resources retrieved: **{len(chk.resources)}**")
                if chk.tools_discovered:
                    with st.expander("Discovered tools"):
                        st.write(", ".join(f"`{t}`" for t in chk.tools_discovered))
    log = ss.mcp_log
    ok_calls = sum(1 for e in log if e.ok)
    st.markdown("---")
    a, b, c = st.columns(3)
    a.metric("Successful requests", ok_calls)
    b.metric("Failed requests", len(log) - ok_calls)
    c.metric("Resources retrieved (session)", len(ss.resources))
    st.subheader("Execution log")
    if not log:
        st.info("No MCP activity yet.")
    else:
        st.dataframe([{"time": datetime.fromtimestamp(e.timestamp).strftime("%H:%M:%S"), "server": e.server, "action": e.action,
                       "target": e.target, "ok": "✅" if e.ok else "❌", "duration (s)": round(e.duration_s, 2),
                       "detail": redact(e.detail)} for e in reversed(log)], use_container_width=True, hide_index=True)

elif page == "Session History":
    st.title("Session History")
    if not ss.history:
        st.info("Roadmaps you generate in this session appear here (kept in memory only; cleared when you close the tab).")
    for i, h in enumerate(reversed(ss.history)):
        idx = len(ss.history) - 1 - i
        c1, c2 = st.columns([4, 1])
        c1.markdown(f"**{h['goal']}** — {h['ts']} · {len(h['roadmap']['days'])} days · {len(h['resources'])} resources")
        if c2.button("Open", key=f"hist_{idx}"):
            ss.roadmap, ss.resources, ss.request, ss.service_results = h["roadmap"], h["resources"], h["request"], h["service_results"]
            ss.done_tasks = set()
            st.success("Loaded. Open **Learning Roadmap** in the sidebar.")
