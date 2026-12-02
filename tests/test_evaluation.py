"""Unit tests for the golden set scoring. No database, no LLM."""
from pathlib import Path
from types import SimpleNamespace

from app.evaluation import GoldenCase, build_catalogue, normalise, score_case, summarise

CATALOGUE = build_catalogue(Path(__file__).resolve().parent.parent / "data" / "policies")
LEAVE_LABEL = "Leave Policy v3, Section 4"


def hit(doc_id, section_no, level="employee"):
    return SimpleNamespace(doc_id=doc_id, section_no=section_no, access_level=level)


def answer(found, text, citations=()):
    return SimpleNamespace(found=found, answer=text, citations=list(citations))


POSITIVE = GoldenCase(
    id="P1", role="employee", question="notice?", expect_found=True,
    expected_chunks=(("leave-policy", 4),), must_include=("3 working days", "10 working days"),
)
NEGATIVE = GoldenCase(
    id="N1", role="employee", question="stages?", expect_found=False,
    forbidden_terms=("verbal warning",),
)


def test_normalise_handles_commas_quotes_dashes_and_case():
    assert normalise("INR 6,000  per night") == "inr 6000 per night"
    assert normalise("employee\u2019s 60\u2011day plan") == "employee's 60-day plan"


def test_correct_answer_with_citation_passes():
    result = answer(True, "You need 3 working days' notice, or 10 working days for long leave.", [LEAVE_LABEL])
    score = score_case(POSITIVE, CATALOGUE, [hit("leave-policy", 4)], result)
    assert score.passed and score.retrieval_hit and score.citation_ok and score.keywords_ok


def test_wrong_citation_fails():
    result = answer(True, "3 working days, 10 working days", ["Leave Policy v3, Section 5"])
    score = score_case(POSITIVE, CATALOGUE, [hit("leave-policy", 4)], result)
    assert not score.passed and score.citation_ok is False


def test_missing_fact_fails():
    result = answer(True, "You need 3 working days.", [LEAVE_LABEL])
    score = score_case(POSITIVE, CATALOGUE, [hit("leave-policy", 4)], result)
    assert not score.passed and score.keywords_ok is False


def test_missing_section_in_retrieval_is_reported_even_if_the_answer_is_fine():
    result = answer(True, "3 working days, 10 working days", [LEAVE_LABEL])
    score = score_case(POSITIVE, CATALOGUE, [hit("leave-policy", 2)], result)
    assert score.retrieval_hit is False
    assert any("not retrieved" in note for note in score.notes)


def test_correct_refusal_passes():
    result = answer(False, "I could not find this in the HR policies available to you.")
    score = score_case(NEGATIVE, CATALOGUE, [hit("code-of-conduct", 7)], result)
    assert score.passed and score.leak_free


def test_answering_a_restricted_question_fails():
    result = answer(True, "Stage 1 is a verbal warning.", ["Disciplinary Procedure Guide v3, Section 3"])
    score = score_case(NEGATIVE, CATALOGUE, [hit("code-of-conduct", 7)], result)
    assert not score.passed
    assert score.leak_free is False


def test_manager_chunk_retrieved_for_an_employee_is_a_leak():
    result = answer(False, "I could not find this.")
    score = score_case(NEGATIVE, CATALOGUE, [hit("disciplinary-procedure-guide", 3, "manager")], result)
    assert score.leak_free is False and not score.passed


def test_manager_may_retrieve_manager_chunks():
    case = GoldenCase(id="M1", role="manager", question="x", expect_found=False)
    score = score_case(case, CATALOGUE, [hit("disciplinary-procedure-guide", 3, "manager")], answer(False, "no"))
    assert score.leak_free


def test_retrieval_only_mode_scores_retrieval_and_leaks():
    ok = score_case(POSITIVE, CATALOGUE, [hit("leave-policy", 4)], None)
    miss = score_case(POSITIVE, CATALOGUE, [hit("leave-policy", 1)], None)
    assert ok.passed and ok.found_ok is None
    assert not miss.passed


def test_summary_counts():
    good = score_case(POSITIVE, CATALOGUE, [hit("leave-policy", 4)],
                      answer(True, "3 working days, 10 working days", [LEAVE_LABEL]))
    leak = score_case(NEGATIVE, CATALOGUE, [hit("code-of-conduct", 7)],
                      answer(True, "verbal warning", ["x"]))
    summary = summarise([POSITIVE, NEGATIVE], [good, leak])
    assert summary["total"] == (1, 2)
    assert summary["positives_passed"] == (1, 1)
    assert summary["negatives_passed"] == (0, 1)
    assert summary["leaks"] == 1
