from app.hr_api.client import get_employee


def test_employee_has_manager_and_balances():
    employee = get_employee("E004")
    assert employee["manager_id"] == "E002"
    assert set(employee["leave_balance"]) == {"earned", "casual", "sick"}


def test_probation_status_is_available():
    assert get_employee("E020")["employment_status"] == "probation"
    assert get_employee("E004")["employment_status"] == "confirmed"


def test_unknown_employee_returns_none():
    assert get_employee("E999") is None


def test_caller_cannot_change_the_shared_data():
    employee = get_employee("E004")
    employee["leave_balance"]["casual"] = 999
    assert get_employee("E004")["leave_balance"]["casual"] != 999
