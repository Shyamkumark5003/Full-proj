from app.rag.access import allowed_access_levels


def test_employee_reads_employee_documents_only():
    assert allowed_access_levels("employee") == ["employee"]


def test_manager_and_hr_admin_read_both_levels():
    assert allowed_access_levels("manager") == ["employee", "manager"]
    assert allowed_access_levels("hr_admin") == ["employee", "manager"]


def test_unknown_role_gets_nothing():
    assert allowed_access_levels("intern") == []
    assert allowed_access_levels("") == []
