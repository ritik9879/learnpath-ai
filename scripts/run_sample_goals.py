"""Runs the 5 workshop sample goals LIVE (real MCP + real Gemini) and saves genuine outputs to outputs/.
Refuses to run without credentials — it never writes sample output by hand.
Usage: python scripts/run_sample_goals.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import load_settings  # noqa: E402
from services.pipeline import generate_learning_path  # noqa: E402
from utils import roadmap_to_json, roadmap_to_markdown, validate_request  # noqa: E402

GOALS = [("Learn Python basics in 5 days", 5), ("Learn SQL for placement preparation in 7 days", 7),
         ("Learn Machine Learning in 15 days", 15), ("Learn Data Structures and Algorithms in 30 days", 30),
         ("Learn Generative AI and MCP in 10 days", 10)]

s = load_settings()
if not s.gemini_api_key or not s.configured_servers():
    sys.exit("Missing GEMINI_API_KEY and/or MCP URLs in .env — nothing was generated (by design).")
os.makedirs("outputs", exist_ok=True)
for i, (goal, days) in enumerate(GOALS, 1):
    print(f"[{i}/5] {goal}")
    try:
        r = generate_learning_path(s, validate_request(goal, days=days, daily_hours=2))
    except Exception as e:  # noqa: BLE001
        print("   FAILED:", type(e).__name__, str(e)[:200])
        continue
    by_id = {x["id"]: x for x in r.resources}
    open(f"outputs/sample_{i}.md", "w").write(roadmap_to_markdown(r.roadmap, by_id))
    open(f"outputs/sample_{i}.json", "w").write(roadmap_to_json(r.roadmap, r.resources, r.request))
    print("   ok:", len(r.resources), "resources;", {k: v.status for k, v in r.service_results.items()})
