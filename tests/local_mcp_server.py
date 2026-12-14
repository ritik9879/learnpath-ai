"""LOCAL TEST MCP SERVER (not Composio, not YouTube/Drive/Notion).

Used only by automated tests to exercise the real MCP client over real
Streamable-HTTP. Its data is obviously synthetic and never shown in the app.
Run: python tests/local_mcp_server.py <port>
"""
import json
import sys

from mcp.server.mcpserver import MCPServer

mcp = MCPServer("local-test-server")


@mcp.tool()
def youtube_search_videos(query: str, max_results: int = 5) -> str:
    """Search YouTube videos by query (TEST DATA)."""
    items = [{"videoId": f"TESTVID{i}", "title": f"[TEST] {query} tutorial {i}",
              "description": "synthetic test description", "channelTitle": "Test Channel"}
             for i in range(min(max_results, 3))]
    return json.dumps({"items": items})


@mcp.tool()
def drive_find_files(query: str) -> str:
    """Search Google Drive files (TEST DATA)."""
    if "nothing" in query.lower():
        return json.dumps({"files": []})
    return json.dumps({"files": [{"id": "f1", "name": f"[TEST] {query} notes.pdf",
                                  "mimeType": "application/pdf", "webViewLink": "https://example.com/test-file",
                                  "modifiedTime": "2026-01-01T00:00:00Z"}]})


@mcp.tool()
def notion_search(query: str) -> str:
    """Search Notion pages (TEST DATA)."""
    return json.dumps({"results": [{"object": "page", "id": "p1", "url": "https://example.com/test-page",
                                    "properties": {"Name": {"type": "title", "title": [{"plain_text": f"[TEST] {query} study page"}]}}}]})


@mcp.tool()
def drive_delete_file(file_id: str) -> str:
    """Delete a Drive file (TEST write tool; must be blocked by the client)."""
    return "deleted"


if __name__ == "__main__":
    port = int(sys.argv[1])
    mcp.run("streamable-http", host="127.0.0.1", port=port)
