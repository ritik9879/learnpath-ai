import streamlit as st

from components.resources import resource_card
from utils import roadmap_to_json, roadmap_to_markdown, roadmap_to_pdf


def render_roadmap(roadmap, resources, request, on_regenerate, on_quiz):
    if not roadmap:
        st.info("No roadmap yet. Go to **Generate Learning Path** first.")
        return
    by_id = {r["id"]: r for r in resources}
    st.title(roadmap["title"])
    if roadmap["summary"]:
        st.write(roadmap["summary"])
    total_h = sum(d["estimated_hours"] for d in roadmap["days"])
    m1, m2, m3 = st.columns(3)
    m1.metric("Duration", f"{len(roadmap['days'])} days")
    m2.metric("Estimated study time", f"{total_h:g} h")
    m3.metric("Resources linked", sum(len(d["resource_ids"]) for d in roadmap["days"]))
    if roadmap["objectives"]:
        st.subheader("Learning objectives")
        for o in roadmap["objectives"]:
            st.markdown(f"- {o}")
    st.subheader("Day-wise schedule")
    for d in roadmap["days"]:
        with st.expander(f"Day {d['day']} — {d['title']}  ·  ~{d['estimated_hours']:g} h", expanded=d["day"] == 1):
            if d["topics"]:
                st.markdown("**Topics:** " + " · ".join(d["topics"]))
            for t in d["tasks"]:
                st.markdown(f"- {t}")
            if d["practice_exercise"]:
                st.markdown(f"**Practice exercise:** {d['practice_exercise']}")
            if d["milestone"]:
                st.success(f"Milestone: {d['milestone']}")
            for rid in d["resource_ids"]:
                if rid in by_id:
                    st.markdown(resource_card(by_id[rid]), unsafe_allow_html=True)
    fp = roadmap["final_project"]
    if fp["title"]:
        st.subheader("Final mini-project")
        st.markdown(f"**{fp['title']}** — {fp['description']}")
    if roadmap["outcomes"]:
        st.subheader("Expected learning outcomes")
        for o in roadmap["outcomes"]:
            st.markdown(f"- {o}")

    st.divider()
    st.subheader("Optional enhancements")
    c1, c2, c3, c4 = st.columns(4)
    c1.download_button("Download Markdown", roadmap_to_markdown(roadmap, by_id), "learning_roadmap.md", "text/markdown")
    c2.download_button("Download JSON", roadmap_to_json(roadmap, resources, request), "learning_roadmap.json", "application/json")
    try:
        c3.download_button("Download PDF", roadmap_to_pdf(roadmap, by_id), "learning_roadmap.pdf", "application/pdf")
    except Exception as e:  # noqa: BLE001
        c3.caption(f"PDF unavailable: {type(e).__name__}")
    if c4.button("Regenerate roadmap", key="btn_regen"):
        on_regenerate()
    st.subheader("AI quiz")
    day_opt = st.selectbox("Quiz scope", ["Whole course"] + [f"Day {d['day']}" for d in roadmap["days"]], key="quiz_scope")
    if st.button("Generate quiz", key="btn_quiz"):
        on_quiz(None if day_opt == "Whole course" else int(day_opt.split()[1]))
    quiz = st.session_state.get("quiz")
    if quiz:
        for qi, q in enumerate(quiz):
            ans = st.radio(f"{qi + 1}. {q['question']}", q["options"], index=None, key=f"quiz_{qi}")
            if ans is not None:
                if q["options"].index(ans) == q["answer_index"]:
                    st.success("Correct. " + q["explanation"])
                else:
                    st.error("Not quite. " + q["explanation"])
