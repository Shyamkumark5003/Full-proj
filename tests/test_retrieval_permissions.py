"""Integration tests: need the database running and scripts/ingest.py done."""
import pytest

pytest.importorskip("psycopg")
pytest.importorskip("fastembed")

from app.db.connection import get_connection  # noqa: E402
from app.rag.retrieval import search_policies  # noqa: E402

MANAGER_QUERIES = [
    "What are the stages of disciplinary action?",
    "What are the salary increment bands for each performance rating?",
    "How do I put an employee on a performance improvement plan?",
    "How many team members may be on leave at the same time?",
    "How long does a disciplinary investigation take?",
]


@pytest.fixture(scope="module", autouse=True)
def require_ingested_database():
    try:
        with get_connection() as conn:
            count = conn.execute("SELECT count(*) FROM policy_chunks").fetchone()[0]
    except Exception as exc:  # database down or .env missing
        pytest.skip(f"database not available: {exc}")
    if count == 0:
        pytest.skip("run scripts/ingest.py first")


@pytest.mark.parametrize("question", MANAGER_QUERIES)
def test_employee_never_receives_manager_content(question):
    hits = search_policies(question, role="employee", top_k=10)
    assert hits
    assert all(hit.access_level == "employee" for hit in hits)


def test_manager_can_find_the_disciplinary_guide():
    hits = search_policies(
        "What are the stages of disciplinary action for misconduct?",
        role="manager",
        top_k=3,
    )
    assert any(hit.doc_id == "disciplinary-procedure-guide" for hit in hits)


def test_employee_finds_earned_leave_notice_rule():
    hits = search_policies(
        "How many days notice do I need for earned leave?", role="employee", top_k=3
    )
    assert any(hit.doc_id == "leave-policy" and hit.section_no == 4 for hit in hits)


def test_unknown_role_gets_no_results():
    assert search_policies("leave notice", role="intern") == []
