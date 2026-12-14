import streamlit as st


def task_keys(roadmap: dict) -> list:
    keys = []
    for d in roadmap["days"]:
        for i, _ in enumerate(d["tasks"]):
            keys.append(f"d{d['day']}-t{i}")
        keys.append(f"d{d['day']}-m")
    return keys


def progress_stats(roadmap: dict, done: set) -> dict:
    keys = task_keys(roadmap)
    total = len(keys)
    completed = sum(1 for k in keys if k in done)
    days_done = sum(1 for d in roadmap["days"]
                    if all(k in done for k in [f"d{d['day']}-t{i}" for i in range(len(d["tasks"]))] + [f"d{d['day']}-m"]))
    return {"total": total, "completed": completed, "remaining": total - completed,
            "percent": round(100 * completed / total) if total else 0,
            "days_done": days_done, "days_total": len(roadmap["days"])}


def render_progress(roadmap):
    st.subheader("Progress Tracker")
    if not roadmap:
        st.info("Generate a learning path first.")
        return
    done: set = st.session_state.setdefault("done_tasks", set())
    s = progress_stats(roadmap, done)
    a, b, c = st.columns(3)
    a.metric("Overall progress", f"{s['percent']}%")
    b.metric("Days completed", f"{s['days_done']} / {s['days_total']}")
    c.metric("Tasks remaining", s["remaining"])
    st.progress(s["percent"] / 100)
    for d in roadmap["days"]:
        with st.expander(f"Day {d['day']}: {d['title']}"):
            for i, t in enumerate(d["tasks"]):
                _check(f"d{d['day']}-t{i}", t, done)
            if d["milestone"]:
                _check(f"d{d['day']}-m", f"Milestone: {d['milestone']}", done)
            else:
                _check(f"d{d['day']}-m", "Day milestone reached", done)


def _check(key, label, done):
    val = st.checkbox(label, value=key in done, key=f"chk_{key}")
    (done.add if val else done.discard)(key)
