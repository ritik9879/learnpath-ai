"""Validation, redaction, and export helpers (pure functions, easy to test)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Iterable, Optional
from urllib.parse import urlparse

MAX_GOAL_LEN = 300
MIN_GOAL_LEN = 3
MAX_DAYS = 60
MAX_DAILY_HOURS = 12.0

SKILL_LEVELS = ["Beginner", "Intermediate", "Advanced"]
LEARNING_STYLES = ["Visual (videos)", "Reading / documentation", "Hands-on practice", "Mixed"]


class ValidationError(ValueError):
    """Raised for invalid user input; message is safe to show to the user."""


@dataclass(frozen=True)
class LearningRequest:
    goal: str
    level: str = "Beginner"
    days: int = 5
    daily_hours: float = 2.0
    style: str = "Mixed"
    resource_types: tuple = ("youtube", "drive", "notion")


def validate_request(goal: Any, level: str = "Beginner", days: Any = 5, daily_hours: Any = 2.0,
                     style: str = "Mixed", resource_types: Iterable[str] = ("youtube", "drive", "notion")) -> LearningRequest:
    if not isinstance(goal, str) or not goal.strip():
        raise ValidationError("Please enter a learning goal (e.g. 'Learn Python basics in 5 days').")
    goal = re.sub(r"\s+", " ", goal.strip())
    if len(goal) < MIN_GOAL_LEN:
        raise ValidationError("Learning goal is too short. Describe what you want to learn.")
    if len(goal) > MAX_GOAL_LEN:
        raise ValidationError(f"Learning goal is too long (max {MAX_GOAL_LEN} characters).")
    if isinstance(days, bool):
        raise ValidationError("Learning duration must be a whole number of days.")
    try:
        d = int(days)
        if float(days) != d:
            raise ValueError
    except (TypeError, ValueError):
        raise ValidationError("Learning duration must be a whole number of days.")
    if not 1 <= d <= MAX_DAYS:
        raise ValidationError(f"Learning duration must be between 1 and {MAX_DAYS} days.")
    try:
        h = float(daily_hours)
    except (TypeError, ValueError):
        raise ValidationError("Daily study hours must be a number.")
    if not 0.25 <= h <= MAX_DAILY_HOURS:
        raise ValidationError(f"Daily study hours must be between 0.25 and {MAX_DAILY_HOURS:g}.")
    if level not in SKILL_LEVELS:
        raise ValidationError("Unknown skill level.")
    if style not in LEARNING_STYLES:
        raise ValidationError("Unknown learning style.")
    rt = tuple(r for r in resource_types if r in ("youtube", "drive", "notion"))
    if not rt:
        raise ValidationError("Select at least one resource source (YouTube, Drive or Notion).")
    return LearningRequest(goal, level, d, h, style, rt)


# ---------- secrets & safety ----------
_SECRET_PATTERNS = [
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),            # Google API keys
    re.compile(r"\bck_[0-9A-Za-z]{8,}\b"),              # Composio consumer keys
    re.compile(r"(?i)(api[_-]?key|token|secret|authorization)\s*[=:]\s*\S+"),
    re.compile(r"(https?://[^\s/]+/[^\s?]*)\?[^\s]*"),   # query strings of URLs
]


def redact(text: Any) -> str:
    """Remove anything that looks like a credential or authenticated URL query."""
    s = str(text)
    s = _SECRET_PATTERNS[0].sub("[REDACTED_KEY]", s)
    s = _SECRET_PATTERNS[1].sub("[REDACTED_KEY]", s)
    s = _SECRET_PATTERNS[2].sub(lambda m: f"{m.group(1)}=[REDACTED]", s)
    s = _SECRET_PATTERNS[3].sub(r"\1?[REDACTED]", s)
    return s


def safe_endpoint(url: str) -> str:
    """Show only scheme + host of an MCP URL (paths/queries may contain tokens)."""
    try:
        p = urlparse(url)
        return f"{p.scheme}://{p.netloc}/…" if p.netloc else "(invalid url)"
    except Exception:
        return "(invalid url)"


def is_safe_link(url: str) -> bool:
    """Only http(s) links from retrieved content are rendered as clickable."""
    try:
        return urlparse(url).scheme in ("http", "https") and bool(urlparse(url).netloc)
    except Exception:
        return False


# ---------- exports ----------
def roadmap_to_markdown(rm: dict, resources_by_id: Optional[dict] = None) -> str:
    resources_by_id = resources_by_id or {}
    L = [f"# {rm.get('title', 'Learning Roadmap')}", ""]
    if rm.get("summary"):
        L += [rm["summary"], ""]
    if rm.get("objectives"):
        L += ["## Learning objectives", *[f"- {o}" for o in rm["objectives"]], ""]
    for day in rm.get("days", []):
        L += [f"## Day {day['day']}: {day['title']}  (~{day.get('estimated_hours', '?')} h)", ""]
        L += [f"**Topics:** {', '.join(day.get('topics', []))}", ""]
        for t in day.get("tasks", []):
            L.append(f"- [ ] {t}")
        if day.get("practice_exercise"):
            L += ["", f"**Practice:** {day['practice_exercise']}"]
        if day.get("milestone"):
            L += ["", f"**Milestone:** {day['milestone']}"]
        for rid in day.get("resource_ids", []):
            r = resources_by_id.get(rid)
            if r:
                L.append(f"- Resource ({r['source']}): [{r['title']}]({r['url']})" if r.get("url") else f"- Resource ({r['source']}): {r['title']}")
        L.append("")
    mp = rm.get("final_project")
    if mp:
        L += ["## Final mini-project", f"**{mp.get('title', '')}** — {mp.get('description', '')}", ""]
    if rm.get("outcomes"):
        L += ["## Expected learning outcomes", *[f"- {o}" for o in rm["outcomes"]], ""]
    return "\n".join(L)


def roadmap_to_json(rm: dict, resources: list, request: Optional[LearningRequest] = None) -> str:
    payload = {"exported_at": datetime.now().isoformat(timespec="seconds"),
               "request": request.__dict__ if request else None, "roadmap": rm, "resources": resources}
    return json.dumps(payload, indent=2, ensure_ascii=False, default=list)


def _latin1(s: str) -> str:
    repl = {"–": "-", "—": "-", "’": "'", "‘": "'", "“": '"', "”": '"', "…": "...", "•": "-", "→": "->"}
    for k, v in repl.items():
        s = s.replace(k, v)
    return s.encode("latin-1", "replace").decode("latin-1")


def roadmap_to_pdf(rm: dict, resources_by_id: Optional[dict] = None) -> bytes:
    """Simple text PDF using core fonts (non-Latin characters are replaced with '?')."""
    from fpdf import FPDF
    md = roadmap_to_markdown(rm, resources_by_id)
    pdf = FPDF()
    pdf.set_auto_page_break(True, 15)
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    width = pdf.w - pdf.l_margin - pdf.r_margin
    for line in md.splitlines():
        text = _latin1(line)
        text = re.sub(r"\[([^\]]*)\]\(([^)]*)\)", r"\1 (\2)", text)
        text = text.replace("**", "")
        if text.startswith("# "):
            pdf.set_font("Helvetica", "B", 18); text = text[2:]
        elif text.startswith("## "):
            pdf.set_font("Helvetica", "B", 13); text = text[3:]
        else:
            pdf.set_font("Helvetica", size=11)
        pdf.set_x(pdf.l_margin)
        # break very long unbroken tokens (URLs) so fpdf can wrap them
        text = re.sub(r"(\S{70})", r"\1 ", text)
        pdf.multi_cell(width, 6, text or " ")
    return bytes(pdf.output())
