# 🎓 LearnPath AI — Intelligent Learning Path Generator

NxtWave **MCP Mega Workshop** · Submission category: **Learning Path Generator (option 4)** · Developer: **Ritik Raj**

Turns a goal such as *"I want to learn Python basics in 5 days"* into a personalised day-by-day roadmap. Real learning resources are retrieved from **YouTube, Google Drive and Notion through Model Context Protocol (MCP) servers**, and **Google Gemini** structures them into a plan.

> **Honest status:** all code and local tests are complete and were executed. Live runs against *your* Gemini key and *your* Composio/Pipedream MCP URLs have **not** been performed yet (I have no credentials) — see [Status](#status). No sample outputs, screenshots or resources in this repo are fabricated.

## Problem & objectives
Learners lose time finding good material and turning it into a schedule. Objectives: (1) retrieve real resources via MCP, (2) generate a personalised schedule with exercises and milestones, (3) track progress, (4) stay safe — read-only access, secrets protected, external content untrusted.

## Features
**Mandatory workshop scope** — Gemini integration · YouTube/Drive/Notion MCP integration with real tool discovery & execution · Composio/MCP URL configuration · Python backend · Streamlit UI · goal input · *Generate Learning Path* · personalised output · resource display.
**Optional enhancements** — dark EdTech dashboard · MCP Activity Monitor · progress tracker · AI quizzes · practice exercises & milestones · roadmap regeneration · Markdown/PDF/JSON export · session history · resource filtering · schema-validated, read-only tool calls.

## Stack
Python 3.10+ · Streamlit · `google-genai` · official `mcp` SDK · Composio (or any Streamable-HTTP MCP provider) · python-dotenv · jsonschema · fpdf2 · pytest.

## Architecture
See [docs/architecture.md](docs/architecture.md).
```
User → Streamlit → validation → orchestrator → MCP client → YouTube / Drive / Notion MCP
     → real resources → Gemini → validated roadmap → dashboard
```

## Quick start (macOS)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # fill in keys
python -m pytest -v
python -m streamlit run app.py   # http://localhost:8501
```
Full beginner guide (Hinglish, key/URL setup, troubleshooting, GitHub, Streamlit Cloud): [docs/setup_guide.md](docs/setup_guide.md).

## Configuration
| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY` | Google AI Studio key (or paste in sidebar) |
| `GEMINI_MODEL` | Optional; default `gemini-3.5-flash` (the reference repo's `gemini-2.5-flash` is deprecated) |
| `COMPOSIO_API_KEY` | Sent as `x-api-key` / `x-consumer-api-key` if your provider needs it |
| `YOUTUBE_MCP_URL`, `GOOGLE_DRIVE_MCP_URL`, `NOTION_MCP_URL` | Authenticated MCP endpoints |

## Usage
Sidebar → keys · **Generate Learning Path** → goal, level, days, hours, style, sources → **Learning Roadmap / Resource Library / Progress Tracker / MCP Activity Monitor / Session History**. Run all five sample goals live (needs credentials): `python scripts/run_sample_goals.py`.

## Testing
`python -m pytest -v` — results of the last real run are in [test-results.txt](test-results.txt): **55 passed, 1 skipped** (the skipped one is the live Gemini test, which needs a key).
Label legend: `mocked` = Gemini or provider faked · `local_mcp` = real MCP protocol over HTTP against `tests/local_mcp_server.py` with synthetic data · `live` = needs real credentials.
Local tests prove the client, schema validation, write-blocking, error handling, parsing logic, UI and end-to-end flow. They do **not** prove your Composio/YouTube/Drive/Notion accounts return parseable results — that requires the live run.

## Security
Secrets only via `.env`/password inputs · `.env` git-ignored · MCP URLs shown as host only · `redact()` on displayed errors · read-only by default (write-looking tools blocked) · retrieved content treated as untrusted (delimited prompt, HTML-escaped, http(s)-only links, Gemini can only cite resource ids) · never put keys in screenshots.

## Known limitations
- Provider tool names/response shapes differ; parsers are generic (JSON-based). A provider that returns plain prose will yield "0 parseable resources" rather than guesses.
- Not yet verified against live Composio/Pipedream accounts or the current Gemini model list at runtime.
- Session history/progress live in memory only. PDF export uses core fonts (non-Latin text becomes `?`).
- The official cheat sheet was not available to me; compliance below is based on your prompt and the reference repo.

## Future improvements
User-approved write mode (create Drive doc / YouTube playlist as in the reference), caching, persistent storage, per-provider parsers, OAuth per user.

## Status
| Item | State |
|---|---|
| Source code, docs, tests (55 pass / 1 skip), Streamlit startup (HTTP 200) | ✅ done & executed |
| Gemini roadmap with your real key | ⏳ pending (needs key) |
| YouTube / Drive / Notion live MCP | ⏳ pending (needs your MCP URLs) |
| Real resources displayed, sample goals live | ⏳ blocked by the two rows above |
| 3 screenshots + Cloudinary URLs + form | ⏳ pending (you must capture; I can't) |

## Workshop compliance checklist
- [x] Gemini integration · [x] YouTube/Drive/Notion MCP code with dynamic discovery · [x] Composio/MCP config · [x] Streamlit + sidebar password key · [x] goal input & Generate button · [x] resources displayed with links
- [ ] Verified live with real credentials · [ ] Screenshots · [ ] Cloudinary URLs · [ ] Official form (do not submit on your behalf)

## Acknowledgment
Reference implementation: [revanthgopi-nw/mcp-learning-path-demo](https://github.com/revanthgopi-nw/mcp-learning-path-demo) (Streamlit + LangGraph + `langchain-mcp-adapters`, Pipedream URLs, Gemini). I inspected it for architecture only; **no code was copied** — this project is an independent implementation on the official MCP SDK. The reference repo ships no LICENSE file; check with the workshop organisers before reusing its code. This repository is MIT-licensed ([LICENSE](LICENSE)).
