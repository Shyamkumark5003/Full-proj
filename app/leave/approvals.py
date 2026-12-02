"""Manager decisions on leave requests. A person decides; no LLM is involved here."""
from __future__ import annotations

from app.audit import record_event
from app.db.connection import get_connection
from app.hr_api.client import get_employee
from app.leave.decision_rules import (
    DecisionError,
    authorise_decision,
    check_decision_input,
)
from app.notify import send_event

PENDING_SQL = """
SELECT id, employee_id, leave_type, start_date, end_date, working_days, reason, created_at
FROM leave_requests
WHERE manager_id = %s AND status = 'pending'
ORDER BY created_at
"""

MINE_SQL = """
SELECT id, leave_type, start_date, end_date, working_days, status, decision_reason
FROM leave_requests
WHERE employee_id = %s
ORDER BY created_at DESC
"""

LOCK_SQL = """
SELECT manager_id, status, employee_id, leave_type, start_date, end_date
FROM leave_requests
WHERE id = %s
FOR UPDATE
"""

DECIDE_SQL = """
UPDATE leave_requests
SET status = %s, decision_reason = %s, decided_by = %s, decided_at = now()
WHERE id = %s
"""


def _as_dicts(cursor) -> list[dict]:
    names = [column.name for column in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


def list_pending(manager_id: str) -> list[dict]:
    """Pending requests waiting for this manager."""
    with get_connection() as conn:
        return _as_dicts(conn.execute(PENDING_SQL, (manager_id,)))


def list_my_requests(employee_id: str) -> list[dict]:
    """All requests of one employee, newest first."""
    with get_connection() as conn:
        return _as_dicts(conn.execute(MINE_SQL, (employee_id,)))


def decide_request(
    request_id: int, actor_id: str, decision: str, reason: str | None = None
) -> dict:
    """Approve or reject a pending request. The row is locked so two decisions cannot clash."""
    try:
        status, cleaned_reason = check_decision_input(decision, reason)
    except DecisionError as exc:
        return exc.as_dict()
    if get_employee(actor_id) is None:
        return DecisionError("unknown_actor", "Unknown user.").as_dict()

    with get_connection() as conn:
        row = conn.execute(LOCK_SQL, (request_id,)).fetchone()
        if row is None:
            return DecisionError("not_found", "Leave request not found.").as_dict()

        manager_id, current_status, employee_id, leave_type, start_date, end_date = row
        try:
            authorise_decision(actor_id, manager_id, current_status)
        except DecisionError as exc:
            if exc.code == "not_your_request":
                record_event(
                    conn, actor_id, "leave_decision_denied", "leave_request",
                    request_id, {"attempted": decision},
                )
            return exc.as_dict()

        conn.execute(DECIDE_SQL, (status, cleaned_reason, actor_id, request_id))

    send_event(
        "hr-leave-decision",
        {
            "event": "leave_request_decided",
            "request_id": request_id,
            "employee_id": employee_id,
            "decided_by": actor_id,
            "decision": status,
            "reason": cleaned_reason or "",
            "leave_type": leave_type,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
        },
    )
    return {
        "ok": True,
        "request_id": request_id,
        "status": status,
        "decided_by": actor_id,
        "decision_reason": cleaned_reason,
    }
