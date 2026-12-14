import streamlit as st

from components.progress import progress_stats

ARCH_DOT = """
digraph G { rankdir=LR; bgcolor="transparent"; node [shape=box, style="rounded,filled", fillcolor="#1b2350", fontcolor="white", color="#7C5CFF", fontname="Helvetica"]; edge [color="#8f9bc7"];
 U [label="User input"]; S [label="Streamlit\\ndashboard"]; V [label="Input\\nvalidation"]; O [label="Python\\norchestrator"]; M [label="MCP client\\n(official SDK)"];
 Y [label="YouTube MCP"]; D [label="Google Drive MCP"]; N [label="Notion MCP"]; G [label="Gemini"]; R [label="Roadmap\\nresults UI"];
 U->S->V->O->M; M->Y; M->D; M->N; Y->G; D->G; N->G; G->R; }
"""


def card(title, big, sub=""):
    return f'<div class="lp-card"><h4>{title}</h4><div class="big">{big}</div><div class="sub">{sub}</div></div>'


def render_home(settings, history, roadmap, resources):
    st.markdown('<div class="lp-hero"><h1>LearnPath AI</h1><p>Personalised learning roadmaps built from <b>real</b> resources '
                'retrieved through Model Context Protocol servers (YouTube, Google Drive, Notion) and structured by Google Gemini.</p></div>',
                unsafe_allow_html=True)
    done = st.session_state.get("done_tasks", set())
    pct = progress_stats(roadmap, done)["percent"] if roadmap else 0
    cols = st.columns(4)
    items = [("Paths generated", str(len(history)), "this session"), ("Resources retrieved", str(len(resources)), "from MCP servers"),
             ("Current progress", f"{pct}%", "active roadmap"), ("MCP servers configured", f"{len(settings.configured_servers())}/3", "URLs provided")]
    for col, it in zip(cols, items):
        col.markdown(card(*it), unsafe_allow_html=True)
    st.write("")
    st.subheader("How it works")
    st.graphviz_chart(ARCH_DOT)
    st.subheader("MCP integrations")
    a, b, c = st.columns(3)
    for col, (name, desc, srv) in zip((a, b, c), [("YouTube", "Finds tutorial videos (titles, descriptions, links).", "youtube"),
                                                 ("Google Drive", "Searches your authorised Drive for study documents.", "drive"),
                                                 ("Notion", "Searches your authorised workspace for study pages.", "notion")]):
        state = "configured" if settings.url_for(srv) else "not configured"
        col.markdown(card(name, "●" if settings.url_for(srv) else "○", f"{desc}<br><i>{state} — live status is on the MCP Activity Monitor</i>"),
                     unsafe_allow_html=True)
