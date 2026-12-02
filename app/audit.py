"""Audit trail helpers. Creation and status changes are logged by a database trigger;
this module logs the rest (for example a denied decision) and reads the trail."""
from __future__ import annotations

from psycopg.types.json import Jsonb

from app.db.connection import get_connection


def record_event(
    conn, actor_id: str, action: str, target_type: str, target_id, details: dict | None = None
) -> None:
    """Add one event using the caller's connection (same transaction)."""
    conn.execute(
        "INSERT INTO audit_events (actor_id, action, target_type, target_id, details) "
        "VALUES (%s, %s, %s, %s, %s)",
        (actor_id, action, target_type, str(target_id), Jsonb(details or {})),
    )


def list_audit_events(target_id=None, limit: int = 50) -> list[dict]:
    """Return events oldest first. Optionally only the events of one target."""
    sql = (
        "SELECT id, occurred_at, actor_id, action, target_type, target_id, details "
        "FROM audit_events"
    )
    params: list = []
    if target_id is not None:
        sql += " WHERE target_id = %s"
        params.append(str(target_id))
    sql += " ORDER BY id DESC LIMIT %s"
    params.append(limit)

    with get_connection() as conn:
        cursor = conn.execute(sql, params)
        names = [column.name for column in cursor.description]
        rows = [dict(zip(names, row)) for row in cursor.fetchall()]
    rows.reverse()
    return rows


def add_event(actor_id: str, action: str, target_type: str, target_id, details: dict | None = None) -> None:
    """Add one event in its own transaction."""
    with get_connection() as conn:
        record_event(conn, actor_id, action, target_type, target_id, details)
