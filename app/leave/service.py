"""Leave balance and pending leave requests (database + mock HR system)."""
from __future__ import annotations

from datetime import date

from app.db.connection import get_connection
from app.hr_api.client import get_employee
from app.leave.rules import LEAVE_TYPES, check_leave_request, describe_dates
from app.notify import send_event

USED_SQL = """
SELECT leave_type, COALESCE(SUM(working_days), 0)
FROM leave_requests
WHERE employee_id = %s AND status IN ('pending', 'approved')
GROUP BY leave_type
"""

OVERLAP_SQL = """
SELECT 1 FROM leave_requests
WHERE employee_id = %s AND status IN ('pending', 'approved')
  AND start_date <= %s AND end_date >= %s
LIMIT 1
"""

INSERT_SQL = """
INSERT INTO leave_requests
    (employee_id, manager_id, leave_type, start_date, end_date, working_days, reason)
VALUES (%s, %s, %s, %s, %s, %s, %s)
RETURNING id
"""


def get_leave_summary(employee_id: str) -> dict | None:
    """Entitlement from the HR system, minus days already pending or approved."""
    employee = get_employee(employee_id)
    if employee is None:
        return None

    with get_connection() as conn:
        rows = conn.execute(USED_SQL, (employee_id,)).fetchall()
    reserved = {leave_type: int(days) for leave_type, days in rows}

    entitlement = employee["leave_balance"]
    return {
        "employee_id": employee_id,
        "name": employee["name"],
        "employment_status": employee["employment_status"],
        "manager_id": employee["manager_id"],
        "entitlement": dict(entitlement),
        "reserved": {t: reserved.get(t, 0) for t in LEAVE_TYPES},
        "available": {t: entitlement[t] - reserved.get(t, 0) for t in LEAVE_TYPES},
    }


def _validate(employee_id: str, leave_type: str, start: date, end: date, today: date):
    """Return (summary, check, errors). Nothing is saved."""
    summary = get_leave_summary(employee_id)
    if summary is None:
        return None, None, ["Employee not found."]
    if not summary["manager_id"]:
        return None, None, ["No approving manager is on file. Please contact HR."]

    check = check_leave_request(
        leave_type=leave_type,
        start=start,
        end=end,
        today=today,
        employment_status=summary["employment_status"],
        available_days=summary["available"].get(leave_type, 0),
    )
    errors = list(check.errors)

    with get_connection() as conn:
        if conn.execute(OVERLAP_SQL, (employee_id, end, start)).fetchone():
            errors.append(
                "You already have a pending or approved request that overlaps these dates."
            )
    return summary, check, errors


def preview_request(
    employee_id: str, leave_type: str, start: date, end: date, today: date | None = None
) -> dict:
    """Check a request against the policy WITHOUT saving it."""
    today = today or date.today()
    summary, check, errors = _validate(employee_id, leave_type, start, end, today)
    if errors:
        return {"ok": False, "errors": errors, "warnings": check.warnings if check else []}
    return {
        "ok": True,
        "preview": True,
        "summary": describe_dates(leave_type, start, end, check.working_days),
        "working_days": check.working_days,
        "available_after": summary["available"][leave_type] - check.working_days,
        "manager_id": summary["manager_id"],
        "warnings": check.warnings,
    }


def create_pending_request(
    employee_id: str,
    leave_type: str,
    start: date,
    end: date,
    reason: str,
    today: date | None = None,
) -> dict:
    """Validate the request against the policy; if valid, store it as pending."""
    today = today or date.today()
    summary, check, errors = _validate(employee_id, leave_type, start, end, today)
    if errors:
        return {"ok": False, "errors": errors, "warnings": check.warnings if check else []}

    with get_connection() as conn:
        request_id = conn.execute(
            INSERT_SQL,
            (employee_id, summary["manager_id"], leave_type, start, end,
             check.working_days, reason),
        ).fetchone()[0]

    send_event(
        "hr-leave-pending",
        {
            "event": "leave_request_pending",
            "request_id": request_id,
            "employee_id": employee_id,
            "employee_name": summary["name"],
            "manager_id": summary["manager_id"],
            "leave_type": leave_type,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "working_days": check.working_days,
            "reason": reason,
        },
    )
    return {
        "ok": True,
        "request_id": request_id,
        "status": "pending",
        "manager_id": summary["manager_id"],
        "leave_type": leave_type,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "working_days": check.working_days,
        "summary": describe_dates(leave_type, start, end, check.working_days),
        "warnings": check.warnings,
    }
