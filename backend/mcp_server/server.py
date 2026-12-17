"""Read-only MCP server for Claude Desktop (stdio) and ChatGPT / remote Claude (HTTP/SSE).

Enables end users to ask natural-language questions about ZingRoll users, videos,
and activity events. The connected LLM inspects the schema/tools, executes safe
read-only queries against the active database (local SQLite or PostgreSQL), and
presents the results in whatever format the user requested.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

# Ensure Django backend root is on sys.path and initialize Django ORM
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from mcp.server.fastmcp import FastMCP  # noqa: E402

from analytics import queries  # noqa: E402

SERVER_INSTRUCTIONS = (
    "You are connected to the ZingRoll read-only analytics database containing users "
    "(analytics_appuser), videos (videos_video), and user activity events "
    "(analytics_activityevent). "
    "When an end user asks a natural-language question about users, searches, engagement, "
    "trends, or behavior:\n"
    "1. Call list_tables_and_schema first if you are unsure about column names, JSON keys, "
    "UUID format, or event_type values.\n"
    "2. Use a specialized tool (get_top_search_queries, get_user_profile, "
    "get_video_engagement, get_activity_trends, get_behavior_summary, list_users) for "
    "common analytics, OR write a safe read-only SELECT/WITH SQL query and call "
    "run_read_only_sql for any custom question.\n"
    "3. Format your final answer clearly in the exact style, structure, or level of detail "
    "the end user asked for (table, summary, bullet list, numbers, etc.)."
)


def build_mcp(host: str = "127.0.0.1", port: int = 8001) -> FastMCP:
    mcp = FastMCP(
        "zingroll-analytics",
        instructions=SERVER_INSTRUCTIONS,
        host=host,
        port=port,
    )

    @mcp.resource("zingroll://schema")
    def database_schema_resource() -> str:
        """Full database schema, relationships, valid enum values, and sample rows as JSON."""
        return json.dumps(queries.list_tables_and_schema(include_samples=True), indent=2)

    @mcp.prompt()
    def analyze_user_behavior(question: str) -> str:
        """Prompt template guiding Claude or ChatGPT to answer a natural-language DB question."""
        return (
            "Answer the following question using the ZingRoll read-only analytics database. "
            "Inspect the schema with list_tables_and_schema if needed, query with the most "
            "appropriate tool or run_read_only_sql, and respond in the format requested.\n\n"
            f"Question: {question}"
        )

    @mcp.tool()
    def get_database_overview() -> dict[str, Any]:
        """Get high-level row counts, event-type distribution, and date range for the database."""
        return queries.get_database_overview()

    @mcp.tool()
    def list_users(
        search: str = "",
        country: str = "",
        device_type: str = "",
        platform: str = "",
        limit: int = 25,
    ) -> dict[str, Any]:
        """List and filter app users with their total activity event count and last active timestamp."""
        return queries.list_users(
            search=search,
            country=country,
            device_type=device_type,
            platform=platform,
            limit=limit,
        )

    @mcp.tool()
    def get_user_profile(identifier: str) -> dict[str, Any]:
        """Fetch a single user's profile (by UUID, username, or email) with activity summary, top searches, and top videos."""
        return queries.get_user_profile(identifier=identifier)

    @mcp.tool()
    def get_user_activity(
        identifier: str,
        event_type: str = "",
        days: int = 30,
        limit: int = 50,
    ) -> dict[str, Any]:
        """Fetch chronological activity events for a user (filterable by event_type and lookback days)."""
        return queries.get_user_activity(
            identifier=identifier,
            event_type=event_type,
            days=days,
            limit=limit,
        )

    @mcp.tool()
    def get_top_search_queries(
        identifier: str = "",
        days: int = 30,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Analyze what a specific user (or all users if identifier is empty) searches for most frequently."""
        return queries.get_top_search_queries(
            identifier=identifier,
            days=days,
            limit=limit,
        )

    @mcp.tool()
    def get_video_engagement(
        video_id: str = "",
        days: int = 30,
        limit: int = 15,
    ) -> dict[str, Any]:
        """Analyze video engagement: views, likes, unlikes, shares, skips, watch time, and completion rate."""
        return queries.get_video_engagement(
            video_id=video_id,
            days=days,
            limit=limit,
        )

    @mcp.tool()
    def get_activity_trends(
        days: int = 14,
        event_type: str = "",
        identifier: str = "",
    ) -> dict[str, Any]:
        """Get daily time-series of event volume and active users (optionally filtered by event_type or user)."""
        return queries.get_activity_trends(
            days=days,
            event_type=event_type,
            identifier=identifier,
        )

    @mcp.tool()
    def get_behavior_summary(
        identifier: str = "",
        days: int = 30,
    ) -> dict[str, Any]:
        """Get a behavioral summary: engagement funnel, peak UTC hours, top tags, filter usage, and device/platform split."""
        return queries.get_behavior_summary(
            identifier=identifier,
            days=days,
        )

    @mcp.tool()
    def list_tables_and_schema(include_samples: bool = True) -> dict[str, Any]:
        """Inspect tables, columns, row counts, relationships, valid enum values, SQL dialect hints, and sample rows before writing SQL."""
        return queries.list_tables_and_schema(include_samples=include_samples)

    @mcp.tool()
    def run_read_only_sql(query: str, limit: int = 100) -> dict[str, Any]:
        """Run any custom read-only SELECT / WITH / EXPLAIN SQL query for ad-hoc natural-language analysis."""
        return queries.run_read_only_sql(query=query, limit=limit)

    return mcp


def _run_http_with_optional_auth(server: FastMCP, transport: str, host: str, port: int) -> None:
    """Run HTTP/SSE transport, enforcing Bearer / X-API-Key auth when MCP_API_KEY is set."""
    api_key = os.environ.get("MCP_API_KEY", "").strip()
    if not api_key:
        server.run(transport=transport)
        return

    import uvicorn
    from starlette.responses import JSONResponse

    app = server.streamable_http_app() if transport == "streamable-http" else server.sse_app()

    class ApiKeyMiddleware:
        def __init__(self, inner_app):
            self.inner_app = inner_app

        async def __call__(self, scope, receive, send):
            if scope["type"] == "http":
                headers = dict(scope.get("headers", []))
                auth_header = headers.get(b"authorization", b"").decode("utf-8", errors="ignore")
                x_api_key = headers.get(b"x-api-key", b"").decode("utf-8", errors="ignore")
                token = ""
                if auth_header.lower().startswith("bearer "):
                    token = auth_header[7:].strip()
                elif x_api_key:
                    token = x_api_key.strip()
                if token != api_key:
                    resp = JSONResponse(
                        {"error": "Unauthorized: missing or invalid MCP API key."},
                        status_code=401,
                    )
                    await resp(scope, receive, send)
                    return
            await self.inner_app(scope, receive, send)

    uvicorn.run(ApiKeyMiddleware(app), host=host, port=port)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ZingRoll Analytics Read-Only MCP Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http", "sse"],
        default="stdio",
        help="Transport protocol: stdio (Claude Desktop/Cursor) or streamable-http/sse (ChatGPT/remote Claude).",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind host for HTTP/SSE mode.")
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("PORT", "8001")),
        help="Bind port for HTTP/SSE mode (defaults to $PORT or 8001).",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    server = build_mcp(host=args.host, port=args.port)
    if args.transport == "stdio":
        server.run(transport="stdio")
    else:
        _run_http_with_optional_auth(server, args.transport, args.host, args.port)
