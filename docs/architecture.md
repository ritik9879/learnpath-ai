# Architecture

```mermaid
flowchart LR
  U[User input] --> S[Streamlit dashboard app.py]
  S --> V[Input validation utils.validate_request]
  V --> O[Orchestrator services/pipeline.py]
  O --> M[MCP client services/mcp_client.py<br/>official MCP Python SDK, Streamable HTTP]
  M --> Y[YouTube MCP]
  M --> D[Google Drive MCP]
  M --> N[Notion MCP]
  Y & D & N --> R[Real resources<br/>titles, URLs, metadata]
  R --> G[Gemini services/gemini_service.py]
  G --> P[Validated roadmap JSON]
  P --> UI[Roadmap / Resources / Progress / Monitor pages]
```

| Component | File | Responsibility |
|---|---|---|
| Dashboard | `app.py`, `components/*` | Navigation, forms, results, monitor, downloads |
| Config | `config.py` | `.env` + sidebar overrides; secrets masked in `repr` |
| Validation / export / redaction | `utils.py` | Input checks, secret redaction, Markdown/JSON/PDF export |
| MCP client | `services/mcp_client.py` | Connect, timeout, error classes, `tools/list`, JSON-Schema argument validation, `tools/call`, execution log, write-tool blocking |
| Resource services | `services/{youtube,drive,notion}_service.py`, `base_service.py` | Pick a discovered read-only search tool, build arguments from its schema, parse the real response |
| Collector / pipeline | `services/collector.py`, `pipeline.py` | Query the 3 servers (failures isolated), then Gemini |
| Gemini | `services/gemini_service.py` | Prompt, JSON parsing, schema validation, retry, error classification |

## Key design decisions
1. **Tools are discovered, never hardcoded.** Composio and Pipedream expose differently named tools, so the app scores discovered read-only tools by keyword and builds arguments from each tool's own schema. If a required argument cannot be filled honestly, the tool is skipped and the failure is shown.
2. **Read-only by default.** Tools that look write-capable (`create/delete/update/...`, or flagged destructive) are blocked by the client. The official reference prompt *creates* a Drive doc and a YouTube playlist; this project deliberately does not.
3. **No fabricated resources.** Gemini sees resources as `{id,title,description}` and can only reference ids. URLs are always taken from the retrieved list; unknown ids are dropped.
4. **Untrusted content.** Retrieved text is delimited as data in the prompt, rendered with HTML-escaping, and only http(s) links are clickable.
5. **Honest status.** The Monitor reads the actual execution log; "Test connection" performs a real connect + `tools/list`.

## Differences from the requested folder layout
Added `services/base_service.py`, `collector.py`, `pipeline.py`, `components/styles.py`, `pytest.ini`, `tests/conftest.py`, `tests/local_mcp_server.py`, `tests/test_app.py` (needed for shared logic and tests). Everything else matches.
