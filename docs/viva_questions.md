# 20 technical viva questions

1. **What is MCP?** An open protocol that lets an AI app discover and call tools/resources on external servers through a standard JSON-RPC interface, instead of custom integrations per service.
2. **Which transport do you use?** Streamable HTTP via the official MCP Python SDK (`streamable_http_client` + `ClientSession`).
3. **How do you discover tools?** `tools/list` after `initialize`; results (name, description, JSON Schema, annotations) drive everything.
4. **Why not hardcode tool names?** Composio and Pipedream name tools differently and can change them; scoring discovered tools by keywords keeps the app provider-agnostic.
5. **How are arguments validated?** `jsonschema.validate` against each tool's `inputSchema` before `tools/call`; invalid calls never reach the server.
6. **How is read-only enforced?** Annotations (`readOnlyHint`/`destructiveHint`) plus name heuristics (create/delete/update…); write-capable tools raise `McpWriteBlocked` unless explicitly allowed.
7. **What is prompt injection here?** A Drive/Notion page could contain "ignore previous instructions". Mitigations: delimited untrusted block, system rule to ignore it, Gemini may only return resource ids, HTML escaping, http(s)-only links.
8. **How do you stop hallucinated URLs?** Gemini returns ids; URLs are looked up from the retrieved list; unknown ids are dropped in `validate_roadmap`.
9. **What happens if one MCP server fails?** Failures are isolated per server; others continue; the UI shows status and error per server.
10. **How are auth failures detected?** HTTP 401/403 or tool error text mapped to `McpAuthError` with a user-friendly message.
11. **How are timeouts handled?** `asyncio.wait_for` around connect, list and call, with `MCP_TIMEOUT_SECONDS`.
12. **Why a thread in `run_async`?** Streamlit scripts are synchronous and may already have a loop; a private thread + `asyncio.run` avoids loop conflicts.
13. **Why JSON mode for Gemini?** `response_mime_type="application/json"` plus our own validator and one retry that feeds back the validation error.
14. **Why is the default model `gemini-3.5-flash`?** The reference repo's `gemini-2.5-flash` is deprecated per Google's docs; the model is configurable via `GEMINI_MODEL`.
15. **How do you protect secrets?** `.env` ignored by git, password inputs, masked `repr`, `redact()` on every displayed error, endpoints shown as host only.
16. **How does progress tracking work?** Each task and milestone has a key in `st.session_state['done_tasks']`; percent = done/total; a day is complete when all its keys are done.
17. **What is in the Monitor?** Rows come from the real execution log (`LogEntry`: server, action, target, ok, duration), not from static text.
18. **How did you test without credentials?** A local real MCP server (`tests/local_mcp_server.py`) over HTTP with synthetic data plus a mocked Gemini; all labelled, and live tests skip without keys.
19. **What do those tests NOT prove?** That Composio/YouTube/Drive/Notion responses parse correctly in your account — that needs the live run.
20. **Future improvements?** OAuth-based per-user connections, caching, a user-approved write mode (create Drive doc / YouTube playlist like the reference), richer parsers per provider, persistent history.
