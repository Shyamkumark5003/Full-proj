"""Integration tests: need the database with the leave_requests table and the audit trigger."""
from datetime import date, timedelta

import pytest

pytest.importorskip("psycopg")

from app.audit import list_audit_events  # noqa: E402
from app.db.connection import get_connection  # noqa: E402
from app.leave.approvals import decide_request, list_my_requests, list_pending  # noqa: E402
from app.leave.service import create_pending_request, get_leave_summary  # noqa: E402

TODAY = date.today()


def next_monday(after_days: int) -> date:
    day = TODAY + timedelta(days=after_days)
    return day + timedelta(days=(7 - day.weekday()) % 7)


@pytest.fixture(scope="module", autouse=True)
def require_audit_table():
    try:
        with get_connection() as conn:
            conn.execute("SELECT 1 FROM audit_events LIMIT 1")
    except Exception as exc:
        pytest.skip(f"audit_events table not available: {exc}")


@pytest.fixture()
def pending_request():
    start = next_monday(60)
    result = create_pending_request(
        "E007", "casual", start, start + timedelta(days=1), "test", today=TODAY
    )
    assert result["ok"], result
    request_id = result["request_id"]
    yield request_id
    with get_connection() as conn:
        conn.execute("DELETE FROM leave_requests WHERE id = %s", (request_id,))
        conn.execute(
            "DELETE FROM audit_events WHERE target_type = 'leave_request' AND target_id = %s",
            (str(request_id),),
        )


def current_status(request_id):
    with get_connection() as conn:
        return conn.execute(
            "SELECT status FROM leave_requests WHERE id = %s", (request_id,)
        ).fetchone()[0]


def test_only_the_assigned_manager_can_decide(pending_request):
    result = decide_request(pending_request, "E003", "approve")
    assert not result["ok"]
    assert result["error_code"] == "not_your_request"
    assert current_status(pending_request) == "pending"
    actions = [event["action"] for event in list_audit_events(pending_request)]
    assert "leave_decision_denied" in actions


def test_employee_cannot_decide_their_own_request(pending_request):
    result = decide_request(pending_request, "E007", "approve")
    assert result["error_code"] == "not_your_request"
    assert current_status(pending_request) == "pending"


def test_manager_can_approve_once(pending_request):
    result = decide_request(pending_request, "E002", "approve")
    assert result["ok"]
    assert current_status(pending_request) == "approved"
    again = decide_request(pending_request, "E002", "reject", "changed my mind")
    assert again["error_code"] == "already_decided"
    assert current_status(pending_request) == "approved"


def test_rejection_needs_a_reason_and_releases_the_days(pending_request):
    reserved_before = get_leave_summary("E007")["reserved"]["casual"]
    missing = decide_request(pending_request, "E002", "reject")
    assert missing["error_code"] == "reason_required"
    assert current_status(pending_request) == "pending"

    result = decide_request(pending_request, "E002", "reject", "Team coverage is too low")
    assert result["ok"]
    assert result["decision_reason"] == "Team coverage is too low"
    assert get_leave_summary("E007")["reserved"]["casual"] == reserved_before - 2


def test_audit_trail_records_creation_and_decision(pending_request):
    decide_request(pending_request, "E002", "approve")
    events = list_audit_events(pending_request)
    assert [event["action"] for event in events] == [
        "leave_request_created",
        "leave_request_approved",
    ]
    assert events[0]["actor_id"] == "E007"
    assert events[1]["actor_id"] == "E002"


def test_pending_list_shows_the_request_to_its_manager_only(pending_request):
    assert pending_request in [row["id"] for row in list_pending("E002")]
    assert pending_request not in [row["id"] for row in list_pending("E003")]


def test_employee_sees_the_decision_and_reason(pending_request):
    decide_request(pending_request, "E002", "reject", "Quarter end freeze")
    mine = {row["id"]: row for row in list_my_requests("E007")}
    assert mine[pending_request]["status"] == "rejected"
    assert mine[pending_request]["decision_reason"] == "Quarter end freeze"


def test_unknown_request_and_unknown_user(pending_request):
    assert decide_request(999999999, "E002", "approve")["error_code"] == "not_found"
    assert decide_request(pending_request, "E999", "approve")["error_code"] == "unknown_actor"
