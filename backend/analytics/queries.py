"""Shared read-only analytics & SQL query functions used by the MCP server."""

from __future__ import annotations

import re
import sqlite3
import uuid
from collections import Counter
from datetime import timedelta
from typing import Any

from django.db import connection
from django.db.models import Avg, Count, Max, Min, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from videos.models import Video
from .models import ActivityEvent, AppUser


_FORBIDDEN_SQL_PATTERN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|VACUUM|REINDEX|GRANT|REVOKE|COPY|EXECUTE|CALL)\b",
    re.IGNORECASE,
)


def _resolve_user(identifier: str) -> AppUser | None:
    ident = (identifier or "").strip()
    if not ident:
        return None
    try:
        parsed = uuid.UUID(ident)
        user = AppUser.objects.filter(id=parsed).first()
        if user:
            return user
    except ValueError:
        pass
    return (
        AppUser.objects.filter(Q(username__iexact=ident) | Q(email__iexact=ident)).first()
    )


def _cutoff(days: int):
    clamped = max(1, min(int(days), 365))
    return timezone.now() - timedelta(days=clamped), clamped


def _strip_sql_comments_and_strings(sql: str) -> str:
    """Remove string literals and comments so keyword checks don't false-positive on values."""
    # Remove /* ... */ comments
    cleaned = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    # Remove -- ... line comments
    cleaned = re.sub(r"--[^\n]*", " ", cleaned)
    # Remove single-quoted strings (including escaped quotes)
    cleaned = re.sub(r"'(?:''|[^'])*'", "''", cleaned)
    return cleaned.strip()


def get_database_overview() -> dict[str, Any]:
    event_counts = dict(
        ActivityEvent.objects.values_list("event_type")
        .annotate(c=Count("id"))
        .order_by("-c")
    )
    date_bounds = ActivityEvent.objects.aggregate(
        earliest=Min("created_at"),
        latest=Max("created_at"),
    )
    return {
        "database_engine": connection.vendor,
        "counts": {
            "app_users": AppUser.objects.count(),
            "active_users": AppUser.objects.filter(is_active=True).count(),
            "videos": Video.objects.count(),
            "activity_events": ActivityEvent.objects.count(),
        },
        "events_by_type": event_counts,
        "event_date_range": {
            "earliest": date_bounds["earliest"].isoformat() if date_bounds["earliest"] else None,
            "latest": date_bounds["latest"].isoformat() if date_bounds["latest"] else None,
        },
    }


def list_users(
    search: str = "",
    country: str = "",
    device_type: str = "",
    platform: str = "",
    limit: int = 25,
) -> dict[str, Any]:
    limit = max(1, min(int(limit), 100))
    qs = AppUser.objects.annotate(event_count=Count("activity_events"))
    if search.strip():
        s = search.strip()
        qs = qs.filter(
            Q(username__icontains=s)
            | Q(email__icontains=s)
            | Q(full_name__icontains=s)
            | Q(city__icontains=s)
        )
    if country.strip():
        qs = qs.filter(country__iexact=country.strip())
    if device_type.strip():
        qs = qs.filter(device_type__iexact=device_type.strip())
    if platform.strip():
        qs = qs.filter(platform__iexact=platform.strip())

    total = qs.count()
    users = [
        {
            "id": str(u.id),
            "username": u.username,
            "email": u.email,
            "full_name": u.full_name,
            "country": u.country,
            "city": u.city,
            "device_type": u.device_type,
            "platform": u.platform,
            "is_active": u.is_active,
            "event_count": u.event_count,
            "created_at": u.created_at.isoformat(),
            "last_active_at": u.last_active_at.isoformat(),
        }
        for u in qs.order_by("-event_count", "-last_active_at")[:limit]
    ]
    return {"total_matching": total, "returned": len(users), "users": users}


def get_user_profile(identifier: str) -> dict[str, Any]:
    user = _resolve_user(identifier)
    if not user:
        return {"error": f"No user found matching '{identifier}'."}

    events = ActivityEvent.objects.filter(user=user)
    by_type = dict(
        events.values_list("event_type").annotate(c=Count("id")).order_by("-c")
    )
    top_searches = list(
        events.filter(event_type=ActivityEvent.EVENT_SEARCH)
        .exclude(search_query="")
        .values("search_query")
        .annotate(count=Count("id"))
        .order_by("-count")[:10]
    )
    watch_stats = events.filter(watch_duration_seconds__isnull=False).aggregate(
        total_watch_seconds=Sum("watch_duration_seconds"),
        avg_watch_seconds=Avg("watch_duration_seconds"),
    )
    sessions = (
        events.exclude(session_id="").values("session_id").distinct().count()
    )
    top_videos = list(
        events.filter(video__isnull=False)
        .values("video__id", "video__title", "video__creator_handle")
        .annotate(
            interactions=Count("id"),
            watch_seconds=Sum("watch_duration_seconds"),
        )
        .order_by("-interactions")[:5]
    )
    for row in top_videos:
        row["video__id"] = str(row["video__id"])

    return {
        "user": {
            "id": str(user.id),
            "username": user.username,
            "email": user.email,
            "full_name": user.full_name,
            "country": user.country,
            "city": user.city,
            "device_type": user.device_type,
            "platform": user.platform,
            "is_active": user.is_active,
            "created_at": user.created_at.isoformat(),
            "last_active_at": user.last_active_at.isoformat(),
        },
        "total_events": events.count(),
        "unique_sessions": sessions,
        "events_by_type": by_type,
        "watch_stats": {
            "total_watch_seconds": watch_stats["total_watch_seconds"] or 0,
            "avg_watch_seconds": round(watch_stats["avg_watch_seconds"] or 0, 2),
        },
        "top_search_queries": top_searches,
        "top_videos": top_videos,
    }


def get_user_activity(
    identifier: str,
    event_type: str = "",
    days: int = 30,
    limit: int = 50,
) -> dict[str, Any]:
    user = _resolve_user(identifier)
    if not user:
        return {"error": f"No user found matching '{identifier}'."}

    cutoff, clamped_days = _cutoff(days)
    limit = max(1, min(int(limit), 200))
    qs = ActivityEvent.objects.filter(user=user, created_at__gte=cutoff).select_related("video")
    if event_type.strip():
        qs = qs.filter(event_type=event_type.strip())

    total = qs.count()
    items = [
        {
            "id": str(e.id),
            "event_type": e.event_type,
            "video_id": str(e.video_id) if e.video_id else None,
            "video_title": e.video.title if e.video else None,
            "search_query": e.search_query or None,
            "watch_duration_seconds": e.watch_duration_seconds,
            "session_id": e.session_id or None,
            "metadata": e.metadata,
            "created_at": e.created_at.isoformat(),
        }
        for e in qs.order_by("-created_at")[:limit]
    ]
    return {
        "username": user.username,
        "days": clamped_days,
        "event_type_filter": event_type.strip() or None,
        "total_matching": total,
        "returned": len(items),
        "events": items,
    }


def get_top_search_queries(
    identifier: str = "",
    days: int = 30,
    limit: int = 20,
) -> dict[str, Any]:
    cutoff, clamped_days = _cutoff(days)
    limit = max(1, min(int(limit), 100))
    qs = ActivityEvent.objects.filter(
        event_type=ActivityEvent.EVENT_SEARCH,
        created_at__gte=cutoff,
    ).exclude(search_query="")

    scope_user = None
    if identifier.strip():
        scope_user = _resolve_user(identifier)
        if not scope_user:
            return {"error": f"No user found matching '{identifier}'."}
        qs = qs.filter(user=scope_user)

    grouped = (
        qs.values("search_query")
        .annotate(
            search_count=Count("id"),
            unique_users=Count("user", distinct=True),
            last_searched_at=Max("created_at"),
        )
        .order_by("-search_count", "-last_searched_at")[:limit]
    )

    results = []
    for row in grouped:
        meta_rows = qs.filter(search_query=row["search_query"]).values_list("metadata", flat=True)
        result_counts = [
            m.get("results_count")
            for m in meta_rows
            if isinstance(m, dict) and isinstance(m.get("results_count"), (int, float))
        ]
        results.append(
            {
                "query": row["search_query"],
                "search_count": row["search_count"],
                "unique_users": row["unique_users"],
                "avg_results_count": round(sum(result_counts) / len(result_counts), 1)
                if result_counts
                else None,
                "last_searched_at": row["last_searched_at"].isoformat(),
            }
        )

    return {
        "user": scope_user.username if scope_user else "all_users",
        "days": clamped_days,
        "total_search_events": qs.count(),
        "top_queries": results,
    }


def get_video_engagement(
    video_id: str = "",
    days: int = 30,
    limit: int = 15,
) -> dict[str, Any]:
    cutoff, clamped_days = _cutoff(days)
    limit = max(1, min(int(limit), 100))
    qs = ActivityEvent.objects.filter(video__isnull=False, created_at__gte=cutoff)

    if video_id.strip():
        try:
            parsed = uuid.UUID(video_id.strip())
        except ValueError:
            return {"error": f"Invalid video UUID '{video_id}'."}
        qs = qs.filter(video_id=parsed)

    rows = (
        qs.values("video__id", "video__title", "video__creator_handle", "video__duration_seconds")
        .annotate(
            views=Count("id", filter=Q(event_type=ActivityEvent.EVENT_VIEW)),
            likes=Count("id", filter=Q(event_type=ActivityEvent.EVENT_LIKE)),
            unlikes=Count("id", filter=Q(event_type=ActivityEvent.EVENT_UNLIKE)),
            shares=Count("id", filter=Q(event_type=ActivityEvent.EVENT_SHARE)),
            skips=Count("id", filter=Q(event_type=ActivityEvent.EVENT_SKIP)),
            unique_users=Count("user", distinct=True),
            total_watch_seconds=Sum("watch_duration_seconds"),
            avg_watch_seconds=Avg("watch_duration_seconds"),
        )
        .order_by("-views", "-likes")[:limit]
    )

    videos = []
    for r in rows:
        dur = r["video__duration_seconds"] or 0
        avg_w = r["avg_watch_seconds"] or 0
        completion_pct = round(min(100.0, (avg_w / dur) * 100.0), 1) if dur > 0 and avg_w > 0 else None
        videos.append(
            {
                "video_id": str(r["video__id"]),
                "title": r["video__title"],
                "creator_handle": r["video__creator_handle"],
                "duration_seconds": dur,
                "views": r["views"],
                "likes": r["likes"],
                "unlikes": r["unlikes"],
                "shares": r["shares"],
                "skips": r["skips"],
                "unique_users": r["unique_users"],
                "total_watch_seconds": r["total_watch_seconds"] or 0,
                "avg_watch_seconds": round(avg_w, 2),
                "avg_completion_pct": completion_pct,
            }
        )
    return {"days": clamped_days, "videos": videos}


def get_activity_trends(
    days: int = 14,
    event_type: str = "",
    identifier: str = "",
) -> dict[str, Any]:
    cutoff, clamped_days = _cutoff(days)
    qs = ActivityEvent.objects.filter(created_at__gte=cutoff)
    if event_type.strip():
        qs = qs.filter(event_type=event_type.strip())
    scope_user = None
    if identifier.strip():
        scope_user = _resolve_user(identifier)
        if not scope_user:
            return {"error": f"No user found matching '{identifier}'."}
        qs = qs.filter(user=scope_user)

    daily = (
        qs.annotate(date=TruncDate("created_at"))
        .values("date")
        .annotate(
            events=Count("id"),
            active_users=Count("user", distinct=True),
        )
        .order_by("date")
    )
    return {
        "user": scope_user.username if scope_user else "all_users",
        "event_type_filter": event_type.strip() or None,
        "days": clamped_days,
        "daily_series": [
            {
                "date": row["date"].isoformat() if row["date"] else None,
                "events": row["events"],
                "active_users": row["active_users"],
            }
            for row in daily
        ],
    }


def get_behavior_summary(identifier: str = "", days: int = 30) -> dict[str, Any]:
    cutoff, clamped_days = _cutoff(days)
    qs = ActivityEvent.objects.filter(created_at__gte=cutoff).select_related("video", "user")

    scope_user = None
    if identifier.strip():
        scope_user = _resolve_user(identifier)
        if not scope_user:
            return {"error": f"No user found matching '{identifier}'."}
        qs = qs.filter(user=scope_user)

    events_by_type = dict(
        qs.values_list("event_type").annotate(c=Count("id")).order_by("-c")
    )

    hour_counts = Counter()
    tag_counts = Counter()
    filter_counts = Counter()
    device_counts = Counter()
    platform_counts = Counter()

    for ev in qs.only("created_at", "event_type", "metadata", "video__tags", "user__device_type", "user__platform"):
        hour_counts[ev.created_at.hour] += 1
        device_counts[ev.user.device_type] += 1
        platform_counts[ev.user.platform] += 1
        if ev.video and isinstance(ev.video.tags, list):
            for t in ev.video.tags:
                tag_counts[str(t).lower()] += 1
        if ev.event_type == ActivityEvent.EVENT_FILTER and isinstance(ev.metadata, dict):
            ftag = ev.metadata.get("filter_tag") or ev.metadata.get("tag")
            if ftag:
                filter_counts[str(ftag).lower()] += 1

    views = events_by_type.get(ActivityEvent.EVENT_VIEW, 0)
    likes = events_by_type.get(ActivityEvent.EVENT_LIKE, 0)
    shares = events_by_type.get(ActivityEvent.EVENT_SHARE, 0)
    skips = events_by_type.get(ActivityEvent.EVENT_SKIP, 0)
    sessions = qs.exclude(session_id="").values("session_id").distinct().count()

    return {
        "scope": scope_user.username if scope_user else "all_users",
        "days": clamped_days,
        "total_events": qs.count(),
        "unique_sessions": sessions,
        "events_by_type": events_by_type,
        "engagement_funnel": {
            "views": views,
            "likes": likes,
            "shares": shares,
            "skips": skips,
            "like_rate_pct": round((likes / views) * 100.0, 1) if views else 0.0,
            "share_rate_pct": round((shares / views) * 100.0, 1) if views else 0.0,
            "skip_rate_pct": round((skips / views) * 100.0, 1) if views else 0.0,
        },
        "peak_hours_utc": [
            {"hour": h, "events": c} for h, c in hour_counts.most_common(5)
        ],
        "top_video_tags": [
            {"tag": t, "interactions": c} for t, c in tag_counts.most_common(10)
        ],
        "top_filters_used": [
            {"filter": f, "uses": c} for f, c in filter_counts.most_common(10)
        ],
        "device_breakdown": dict(device_counts),
        "platform_breakdown": dict(platform_counts),
    }


def list_tables_and_schema(include_samples: bool = True) -> dict[str, Any]:
    """Return full table schema, row counts, foreign keys, valid enums, and sample rows for NL-to-SQL."""
    tables = ["analytics_appuser", "analytics_activityevent", "videos_video"]
    schema: dict[str, Any] = {}
    samples: dict[str, list[dict[str, Any]]] = {}
    row_counts: dict[str, int] = {}

    with connection.cursor() as cursor:
        for table in tables:
            try:
                desc = connection.introspection.get_table_description(cursor, table)
                schema[table] = [
                    {
                        "column": col.name,
                        "type_code": str(col.type_code),
                        "null_ok": bool(col.null_ok),
                    }
                    for col in desc
                ]
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                row_counts[table] = cursor.fetchone()[0]
                if include_samples:
                    cursor.execute(f"SELECT * FROM {table} LIMIT 3")
                    cols = [d[0] for d in cursor.description] if cursor.description else []
                    samples[table] = [
                        {k: (str(v) if not isinstance(v, (int, float, bool, type(None))) else v) for k, v in zip(cols, r)}
                        for r in cursor.fetchall()
                    ]
            except Exception as exc:
                schema[table] = {"error": str(exc)}

    result: dict[str, Any] = {
        "database_engine": connection.vendor,
        "sql_dialect_hint": (
            "SQLite: UUID columns are stored as 32-char hex strings without hyphens. "
            "Use json_extract(metadata, '$.key') for JSON fields and strftime('%Y-%m-%d', created_at) for dates."
            if connection.vendor == "sqlite"
            else "PostgreSQL: Use metadata->>'key' for JSON fields and DATE_TRUNC('day', created_at) for dates."
        ),
        "row_counts": row_counts,
        "relationships": [
            "analytics_activityevent.user_id -> analytics_appuser.id (many-to-one)",
            "analytics_activityevent.video_id -> videos_video.id (nullable many-to-one)",
        ],
        "valid_enum_values": {
            "analytics_activityevent.event_type": [c[0] for c in ActivityEvent.EVENT_TYPE_CHOICES],
            "analytics_appuser.device_type": [c[0] for c in AppUser.DEVICE_CHOICES],
            "analytics_appuser.platform": [c[0] for c in AppUser.PLATFORM_CHOICES],
        },
        "tables": schema,
    }
    if include_samples:
        result["sample_rows"] = samples
    return result


def run_read_only_sql(query: str, limit: int = 100) -> dict[str, Any]:
    raw_sql = (query or "").strip()
    if not raw_sql:
        return {"error": "SQL query cannot be empty."}

    # Allow at most a single trailing semicolon
    if raw_sql.endswith(";"):
        raw_sql = raw_sql[:-1].strip()

    stripped = _strip_sql_comments_and_strings(raw_sql)
    if ";" in stripped:
        return {"error": "Multiple SQL statements are not allowed."}

    first_word = stripped.split(None, 1)[0].upper() if stripped else ""
    if first_word not in ("SELECT", "WITH", "EXPLAIN"):
        return {"error": "Only read-only SELECT, WITH, or EXPLAIN queries are allowed."}

    if _FORBIDDEN_SQL_PATTERN.search(stripped):
        return {"error": "Query contains a forbidden write/DDL keyword."}

    limit = max(1, min(int(limit), 500))

    if connection.vendor == "sqlite":
        db_name = str(connection.settings_dict["NAME"])
        if db_name == ":memory:" or db_name.startswith("file:"):
            with connection.cursor() as cursor:
                cursor.execute("PRAGMA query_only = ON")
                try:
                    cursor.execute(raw_sql)
                    columns = [d[0] for d in cursor.description] if cursor.description else []
                    rows = cursor.fetchmany(limit + 1)
                finally:
                    cursor.execute("PRAGMA query_only = OFF")
        else:
            ro_uri = f"file:{db_name}?mode=ro"
            with sqlite3.connect(ro_uri, uri=True) as conn:
                cursor = conn.cursor()
                cursor.execute(raw_sql)
                columns = [d[0] for d in cursor.description] if cursor.description else []
                rows = cursor.fetchmany(limit + 1)
    else:
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION READ ONLY")
            cursor.execute(raw_sql)
            columns = [d[0] for d in cursor.description] if cursor.description else []
            rows = cursor.fetchmany(limit + 1)

    truncated = len(rows) > limit
    rows = rows[:limit]
    return {
        "columns": columns,
        "row_count": len(rows),
        "truncated": truncated,
        "rows": [dict(zip(columns, r)) for r in rows],
    }
