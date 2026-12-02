"""Checks that the golden set itself is sound. No database, no LLM."""
from pathlib import Path

from app.evaluation import build_catalogue, load_golden_set, normalise

ROOT = Path(__file__).resolve().parent.parent
CASES = load_golden_set(ROOT / "eval" / "golden_set.json")
CATALOGUE = build_catalogue(ROOT / "data" / "policies")


def test_golden_set_is_big_enough_and_has_unique_ids():
    assert len(CASES) >= 15
    assert len({case.id for case in CASES}) == len(CASES)


def test_at_least_three_questions_an_employee_must_not_be_able_to_answer():
    negatives = [c for c in CASES if c.role == "employee" and not c.expect_found and c.forbidden_terms]
    assert len(negatives) >= 3


def test_every_expected_section_exists():
    for case in CASES:
        for key in case.expected_chunks:
            assert key in CATALOGUE, f"{case.id}: {key} is not a real section"


def test_positive_cases_name_a_section_the_role_may_read():
    for case in CASES:
        if not case.expect_found:
            continue
        assert case.expected_chunks, case.id
        for key in case.expected_chunks:
            level = CATALOGUE[key]["access_level"]
            assert level == "employee" or case.role in ("manager", "hr_admin"), case.id


def test_expected_facts_really_appear_in_the_expected_sections():
    for case in CASES:
        text = normalise(" ".join(CATALOGUE[key]["text"] for key in case.expected_chunks))
        for term in case.must_include:
            assert normalise(term) in text, f"{case.id}: '{term}' not in the expected section"


def test_forbidden_terms_really_come_from_manager_only_documents():
    manager_text = normalise(
        " ".join(item["text"] for item in CATALOGUE.values() if item["access_level"] == "manager")
    )
    for case in CASES:
        for term in case.forbidden_terms:
            assert normalise(term) in manager_text, f"{case.id}: '{term}' is not manager-only text"
