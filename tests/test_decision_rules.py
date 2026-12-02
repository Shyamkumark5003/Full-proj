"""Unit tests for the decision rules. No database."""
from app.leave.decision_rules import (
    MAX_REASON_CHARS,
    DecisionError,
    authorise_decision,
    check_decision_input,
)


def expect_error(func, code):
    try:
        func()
    except DecisionError as exc:
        assert exc.code == code, exc.code
        assert exc.as_dict()["ok"] is False
        return
    raise AssertionError(f"expected DecisionError {code}")


def test_approval_does_not_need_a_reason():
    assert check_decision_input("approve", None) == ("approved", None)
    assert check_decision_input("approve", "  ") == ("approved", None)


def test_approval_may_carry_a_reason():
    assert check_decision_input("approve", " Enjoy! ") == ("approved", "Enjoy!")


def test_rejection_needs_a_written_reason():
    expect_error(lambda: check_decision_input("reject", None), "reason_required")
    expect_error(lambda: check_decision_input("reject", "   "), "reason_required")
    expect_error(lambda: check_decision_input("reject", "no"), "reason_required")


def test_rejection_with_a_reason_is_accepted():
    status, reason = check_decision_input("reject", "Team coverage is too low")
    assert status == "rejected"
    assert reason == "Team coverage is too low"


def test_unknown_decision_is_refused():
    expect_error(lambda: check_decision_input("maybe", "x" * 10), "invalid_decision")
    expect_error(lambda: check_decision_input("", None), "invalid_decision")


def test_very_long_reason_is_cut():
    _, reason = check_decision_input("reject", "x" * 1000)
    assert len(reason) == MAX_REASON_CHARS


def test_only_the_assigned_manager_may_decide():
    authorise_decision("E002", "E002", "pending")
    expect_error(lambda: authorise_decision("E003", "E002", "pending"), "not_your_request")
    expect_error(lambda: authorise_decision("E004", "E002", "pending"), "not_your_request")


def test_a_request_can_only_be_decided_once():
    expect_error(lambda: authorise_decision("E002", "E002", "approved"), "already_decided")
    expect_error(lambda: authorise_decision("E002", "E002", "rejected"), "already_decided")


def test_wrong_manager_is_reported_before_the_status():
    expect_error(lambda: authorise_decision("E003", "E002", "approved"), "not_your_request")
