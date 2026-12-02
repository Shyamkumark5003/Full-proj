"""Integration tests: need the database running with the leave_requests table."""
from datetime import date, timedelta

import pytest

pytest.importorskip("psycopg")

from app.db.connection import get_connection  # noqa: E402
from app.leave.service import create_pending_request, get_leave_summary  # noqa: E402

TODAY = date.today()


def next_monday(after_days: int) -> date:
    day = TODAY + timedelta(days=after_days)
    return day + timedelta(days=(7 - day.weekday()) % 7)


@pytest.fixture(scope="module", autouse=True)
def require_leave_table():
    try:
        with get_connection() as conn:
            conn.execute("SELECT 1 FROM leave_requests LIMIT 1")
    except Exception as exc:
        pytest.skip(f"leave_requests table not available: {exc}")


def delete_request(request_id):
    with get_connection() as conn:
        conn.execute("DELETE FROM leave_requests WHERE id = %s", (request_id,))


def test_valid_request_is_stored_as_pending_and_reduces_available_days():
    start = next_monday(30)
    end = start + timedelta(days=1)
    before = get_leave_summary("E004")["available"]["casual"]
    result = create_pending_request("E004", "casual", start, end, "test", today=TODAY)
    try:
        assert result["ok"]
        assert result["status"] == "pending"
        assert result["manager_id"] == "E002"
        assert get_leave_summary("E004")["available"]["casual"] == before - 2
    finally:
        if result.get("request_id"):
            delete_request(result["request_id"])


def test_overlapping_request_is_rejected():
    start = next_monday(40)
    first = create_pending_request("E005", "casual", start, start, "test", today=TODAY)
    try:
        assert first["ok"]
        second = create_pending_request("E005", "casual", start, start, "again", today=TODAY)
        assert not second["ok"]
        assert any("overlaps" in e for e in second["errors"])
    finally:
        if first.get("request_id"):
            delete_request(first["request_id"])


def test_policy_violation_is_not_stored():
    start = next_monday(30)
    result = create_pending_request(
        "E004", "casual", start, start + timedelta(days=4), "too long", today=TODAY
    )
    assert not result["ok"]
    assert "request_id" not in result


def test_unknown_employee():
    result = create_pending_request("E999", "casual", next_monday(30), next_monday(30), "x")
    assert not result["ok"]


def test_preview_checks_the_request_but_saves_nothing():
    from app.leave.service import preview_request

    start = next_monday(30)
    before = get_leave_summary("E006")["available"]["casual"]
    result = preview_request("E006", "casual", start, start + timedelta(days=2), today=TODAY)
    assert result["ok"]
    assert result["preview"] is True
    assert "Mon" in result["summary"] and "3 working days" in result["summary"]
    assert get_leave_summary("E006")["available"]["casual"] == before


def test_preview_reports_policy_errors():
    from app.leave.service import preview_request

    start = next_monday(30)
    result = preview_request("E006", "casual", start, start + timedelta(days=4), today=TODAY)
    assert not result["ok"]
    assert result["errors"]
