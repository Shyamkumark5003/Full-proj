"""Unit tests for the leave policy rules. No database, no network."""
from datetime import date

from app.leave.rules import check_leave_request, count_working_days, notice_working_days

TODAY = date(2026, 12, 1)  # a Tuesday


def check(leave_type, start, end, status="confirmed", available=10, today=TODAY):
    return check_leave_request(
        leave_type=leave_type,
        start=start,
        end=end,
        today=today,
        employment_status=status,
        available_days=available,
    )


def test_working_days_skip_weekends():
    assert count_working_days(date(2026, 12, 7), date(2026, 12, 11)) == 5
    assert count_working_days(date(2026, 12, 4), date(2026, 12, 7)) == 2
    assert count_working_days(date(2026, 12, 5), date(2026, 12, 6)) == 0


def test_notice_counts_working_days_after_today_up_to_start():
    assert notice_working_days(TODAY, date(2026, 12, 2)) == 1
    assert notice_working_days(TODAY, date(2026, 12, 4)) == 3
    assert notice_working_days(TODAY, TODAY) == 0


def test_three_days_casual_leave_next_week_is_ok():
    result = check("casual", date(2026, 12, 7), date(2026, 12, 9), available=6)
    assert result.ok
    assert result.working_days == 3


def test_casual_leave_over_three_days_is_rejected():
    result = check("casual", date(2026, 12, 7), date(2026, 12, 10))
    assert not result.ok
    assert any("3 consecutive" in e for e in result.errors)


def test_casual_leave_needs_one_working_days_notice():
    result = check("casual", TODAY, TODAY)
    assert not result.ok
    assert any("1 working day" in e for e in result.errors)


def test_short_earned_leave_needs_three_working_days_notice():
    too_soon = check("earned", date(2026, 12, 3), date(2026, 12, 3))
    enough = check("earned", date(2026, 12, 4), date(2026, 12, 4))
    assert not too_soon.ok
    assert enough.ok


def test_earned_leave_over_five_days_needs_ten_working_days_notice():
    soon = check("earned", date(2026, 12, 7), date(2026, 12, 14))
    later = check("earned", date(2026, 12, 21), date(2026, 12, 28))
    assert not soon.ok
    assert any("10 working days" in e for e in soon.errors)
    assert later.ok


def test_earned_leave_over_fifteen_days_needs_hr_approval():
    result = check("earned", date(2027, 1, 4), date(2027, 1, 25), available=20)
    assert not result.ok
    assert any("HR admin" in e for e in result.errors)


def test_probation_employee_cannot_take_earned_leave_but_can_take_casual():
    earned = check("earned", date(2026, 12, 21), date(2026, 12, 22), status="probation")
    casual = check("casual", date(2026, 12, 7), date(2026, 12, 8), status="probation")
    assert not earned.ok
    assert casual.ok


def test_not_enough_balance_is_rejected():
    result = check("casual", date(2026, 12, 7), date(2026, 12, 9), available=2)
    assert not result.ok
    assert any("Not enough casual leave" in e for e in result.errors)


def test_sick_leave_today_is_ok_and_past_dates_are_not():
    today_ok = check("sick", TODAY, TODAY)
    past = check("sick", date(2026, 11, 30), date(2026, 11, 30))
    assert today_ok.ok
    assert not past.ok


def test_long_sick_leave_gives_a_medical_certificate_warning():
    result = check("sick", TODAY, date(2026, 12, 3))
    assert result.ok
    assert any("medical certificate" in w for w in result.warnings)


def test_all_problems_are_reported_together():
    result = check("casual", TODAY, date(2026, 12, 4), available=1)
    assert len(result.errors) >= 3


def test_bad_dates_and_unknown_type():
    assert not check("casual", date(2026, 12, 9), date(2026, 12, 7)).ok
    assert not check("casual", date(2026, 12, 5), date(2026, 12, 6)).ok
    assert not check("holiday", date(2026, 12, 7), date(2026, 12, 7)).ok


def test_describe_dates_shows_weekdays_and_working_days():
    from app.leave.rules import describe_dates

    text = describe_dates("casual", date(2026, 12, 7), date(2026, 12, 9), 3)
    assert text == "casual leave, Mon 2026-12-07 to Wed 2026-12-09 (3 working days)"
    wrong = describe_dates("casual", date(2026, 12, 4), date(2026, 12, 6), 1)
    assert wrong == "casual leave, Fri 2026-12-04 to Sun 2026-12-06 (1 working day)"
