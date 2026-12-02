"""In-app notifications. Written by the n8n workflow, read in the UI."""
from __future__ import annotations

from app.db.connection import get_connection

INSERT_SQL = (
    "INSERT INTO notifications (recipient_id, request_id, message) "
    "VALUES (%s, %s, %s) RETURNING id"
)
LIST_SQL = (
    "SELECT id, request_id, message, is_read, created_at FROM notifications "
    "WHERE recipient_id = %s ORDER BY id DESC LIMIT %s"
)
READ_SQL = "UPDATE notifications SET is_read = TRUE WHERE recipient_id = %s AND is_read = FALSE"


def add_notification(recipient_id: str, message: str, request_id: int | None = None) -> int:
    with get_connection() as conn:
        return conn.execute(INSERT_SQL, (recipient_id, request_id, message)).fetchone()[0]


def list_notifications(recipient_id: str, limit: int = 50) -> list[dict]:
    with get_connection() as conn:
        cursor = conn.execute(LIST_SQL, (recipient_id, limit))
        names = [column.name for column in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]


def mark_all_read(recipient_id: str) -> int:
    with get_connection() as conn:
        return conn.execute(READ_SQL, (recipient_id,)).rowcount
