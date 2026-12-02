"""Leave rules from Leave Policy v3. Pure functions: no database, no network.

Working days are Monday to Friday. Public holidays are not subtracted because
the holiday list is not part of the seed data (known simplification).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

LEAVE_TYPES = ("earned", "casual", "sick")


@dataclass(frozen=True)
class LeaveCheck:
    ok: bool
    working_days: int
    errors: list[str]
    warnings: list[str]


def count_working_days(start: date, end: date) -> int:
    """Working days from start to end, both included."""
    days = 0
    current = start
    while current <= end:
        if current.weekday() < 5:
            days += 1
        current += timedelta(days=1)
    return days


def notice_working_days(today: date, start: date) -> int:
    """Working days after today, up to and including the start date."""
    if start <= today:
        return 0
    return count_working_days(today + timedelta(days=1), start)


def check_leave_request(
    *,
    leave_type: str,
    start: date,
    end: date,
    today: date,
    employment_status: str,
    available_days: int,
) -> LeaveCheck:
    """Check a leave request against the policy. Collects every problem found."""
    errors: list[str] = []
    warnings: list[str] = []

    if leave_type not in LEAVE_TYPES:
        return LeaveCheck(False, 0, [f"Unknown leave type '{leave_type}'."], [])
    if end < start:
        return LeaveCheck(False, 0, ["The end date is before the start date."], [])

    working_days = count_working_days(start, end)
    if working_days == 0:
        return LeaveCheck(False, 0, ["The dates contain no working days."], [])

    if employment_status == "probation" and leave_type == "earned":
        errors.append(
            "Earned leave is not available during probation "
            "(Leave Policy v3, Section 3). Use casual or sick leave."
        )

    notice = notice_working_days(today, start)
    if leave_type == "earned":
        required = 3 if working_days <= 5 else 10
        if notice < required:
            errors.append(
                f"Earned leave of {working_days} working days needs at least "
                f"{required} working days' notice; you gave {notice} "
                "(Leave Policy v3, Section 4)."
            )
    elif leave_type == "casual":
        if notice < 1:
            errors.append(
                "Casual leave needs at least 1 working day's notice "
                "(Leave Policy v3, Section 4)."
            )
    elif start < today:
        errors.append(
            "Sick leave must be reported on the first day of absence. "
            "Dates in the past cannot be requested here; please contact HR."
        )

    if leave_type == "casual" and working_days > 3:
        errors.append(
            "Casual leave cannot exceed 3 consecutive working days "
            "(Leave Policy v3, Section 5)."
        )
    if leave_type == "earned" and working_days > 15:
        errors.append(
            "Earned leave of more than 15 consecutive working days needs written "
            "approval from the HR admin (Leave Policy v3, Section 5)."
        )
    if leave_type == "sick" and working_days > 2:
        warnings.append(
            "A medical certificate is required for sick leave of more than "
            "2 consecutive working days (Leave Policy v3, Section 5)."
        )

    if working_days > available_days:
        errors.append(
            f"Not enough {leave_type} leave: {available_days} working days "
            f"available, {working_days} requested."
        )

    return LeaveCheck(not errors, working_days, errors, warnings)


WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def describe_dates(leave_type: str, start: date, end: date, working_days: int) -> str:
    """One readable line with weekday names, so mistakes in the dates are easy to spot."""
    unit = "working day" if working_days == 1 else "working days"
    return (
        f"{leave_type} leave, {WEEKDAYS[start.weekday()]} {start.isoformat()} "
        f"to {WEEKDAYS[end.weekday()]} {end.isoformat()} ({working_days} {unit})"
    )
