# ZingRoll Analytics MCP Server

Read-only Model Context Protocol (MCP) server built with `FastMCP` and connected directly to the Django backend database (`backend/db.sqlite3` locally, or `DATABASE_URL` PostgreSQL when uncommented in `backend/.env`).

Designed for **natural-language database querying** from **Claude** and **ChatGPT**: the LLM inspects the schema (`list_tables_and_schema` or the `zingroll://schema` resource), picks a pre-built analytics tool or executes a safe read-only `SELECT` / `WITH` query via `run_read_only_sql`, and answers in the exact format the user asks for.

## Setup

```bash
cd /Users/apple/Desktop/zingroll_assignment/backend
source venv/bin/activate
pip install "mcp[cli]>=1.6,<2.0"

# Local SQLite is currently enabled and seeded with 10,000 users & 263,916 events.
# To re-generate anytime:
python manage.py seed_analytics --users 10000 --reset
```

## 1. Connect Claude Desktop / Cursor (Local `stdio`)

Add this to `claude_desktop_config.json` (or `.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "zingroll-analytics": {
      "command": "/Users/apple/Desktop/zingroll_assignment/backend/venv/bin/python",
      "args": ["/Users/apple/Desktop/zingroll_assignment/backend/mcp_server/server.py"]
    }
  }
}
```

## 2. Connect ChatGPT / Remote Claude Connectors (`streamable-http`)

ChatGPT and remote Claude.ai connectors require a public HTTPS MCP endpoint rather than local `stdio`.

Start the server in HTTP mode:

```bash
cd /Users/apple/Desktop/zingroll_assignment/backend
source venv/bin/activate
python mcp_server/server.py --transport streamable-http --host 0.0.0.0 --port 8001
```

Expose port `8001` with a tunnel for local testing (e.g., `ngrok http 8001` or `cloudflared tunnel --url http://localhost:8001`), then add the resulting `https://<tunnel-url>/mcp` URL as a custom MCP connector in **ChatGPT** (Settings → Connectors / Apps → Create custom MCP server) or **Claude.ai** (Settings → Integrations / Connectors).

> **Note:** For production, put authentication in front of the HTTP endpoint before exposing real user data publicly.

## Available MCP Tools & Resources

- **Resource**: `zingroll://schema` (tables, columns, row counts, relationships, valid enum values, SQL dialect hints, and sample rows)
- **Prompt**: `analyze_user_behavior`
- **Tools**:
  - `list_tables_and_schema` — schema, relationships, enums, dialect hints & sample rows
  - `run_read_only_sql` — any custom read-only `SELECT` / `WITH` / `EXPLAIN` query
  - `get_database_overview` — row counts, event distribution & date range
  - `list_users` — search/filter users with event counts
  - `get_user_profile` — single user profile, top searches, watch stats & top videos
  - `get_user_activity` — chronological event log for a user
  - `get_top_search_queries` — most frequent searches globally or per user
  - `get_video_engagement` — views, likes, unlikes, shares, skips, watch time & completion %
  - `get_activity_trends` — daily event & active user series
  - `get_behavior_summary` — engagement funnel, peak hours (UTC), top tags, filters & device/platform split
