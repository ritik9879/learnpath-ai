import html

import streamlit as st

from utils import is_safe_link

PILL = {"youtube": ("lp-yt", "YouTube"), "drive": ("lp-gd", "Google Drive"), "notion": ("lp-nt", "Notion")}


def resource_card(r: dict) -> str:
    cls, label = PILL.get(r["source"], ("lp-nt", r["source"]))
    title = html.escape(r["title"])
    if r.get("url") and is_safe_link(r["url"]):
        head = f'<a href="{html.escape(r["url"], quote=True)}" target="_blank" rel="noopener noreferrer">{title}</a>'
    else:
        head = f"<b>{title}</b> <span class='lp-mute'>(no link provided by server)</span>"
    meta = " · ".join(html.escape(str(v)) for v in (r.get("meta") or {}).values() if v)
    desc = f'<div class="desc">{html.escape(r["description"])}</div>' if r.get("description") else ""
    meta_html = f'<div class="meta">{meta}</div>' if meta else ""
    return f'<div class="lp-res"><span class="lp-pill {cls}">{label}</span>{head}{meta_html}{desc}</div>'


def render_resource_library(resources: list, service_results: dict):
    st.subheader("Resource Library")
    st.caption("Everything here was returned by your MCP servers. Nothing is generated or simulated.")
    if not resources:
        st.info("No resources yet. Generate a learning path with at least one MCP server configured.")
    c1, c2 = st.columns([2, 1])
    query = c1.text_input("Filter by keyword", key="res_filter_q", placeholder="e.g. pandas")
    sources = c2.multiselect("Sources", ["youtube", "drive", "notion"], default=["youtube", "drive", "notion"], key="res_filter_src")
    tabs = st.tabs(["YouTube videos", "Google Drive documents", "Notion pages"])
    for tab, src in zip(tabs, ["youtube", "drive", "notion"]):
        with tab:
            items = [r for r in resources if r["source"] == src and src in sources
                     and (not query or query.lower() in (r["title"] + r.get("description", "")).lower())]
            sr = service_results.get(src)
            if items:
                for r in items:
                    st.markdown(resource_card(r), unsafe_allow_html=True)
            elif sr is None:
                st.caption("This source was not queried.")
            elif sr.status == "empty":
                st.warning("Connected, but the search returned no results for this topic.")
            elif sr.status in ("auth_failed", "failed", "timeout", "not_configured"):
                st.error(f"No resources: {sr.error or sr.status}")
            else:
                st.caption("No matching resources.")
