"""Scoring for the golden set. Pure functions: no database, no LLM."""
from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.rag.chunking import chunk_policy_file

ROLES = {"employee", "manager", "hr_admin"}
REQUIRED_KEYS = ("id", "role", "question", "expect_found")


@dataclass(frozen=True)
class GoldenCase:
    id: str
    role: str
    question: str
    expect_found: bool
    expected_chunks: tuple[tuple[str, int], ...] = ()
    must_include: tuple[str, ...] = ()
    forbidden_terms: tuple[str, ...] = ()
    notes: str = ""


@dataclass(frozen=True)
class CaseScore:
    case_id: str
    passed: bool
    retrieval_hit: bool | None
    found_ok: bool | None
    citation_ok: bool | None
    keywords_ok: bool | None
    leak_free: bool
    notes: tuple[str, ...] = ()


def normalise(text: str) -> str:
    """Lower case, straight quotes and dashes, no thousands separators, single spaces."""
    text = text.lower()
    for fancy, plain in (("\u2019", "'"), ("\u2018", "'"), ("\u2010", "-"), ("\u2011", "-"), ("\u2013", "-")):
        text = text.replace(fancy, plain)
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    return re.sub(r"\s+", " ", text).strip()


def load_golden_set(path: Path) -> list[GoldenCase]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    cases = []
    for item in raw:
        missing = [key for key in REQUIRED_KEYS if key not in item]
        if missing:
            raise ValueError(f"{item.get('id', '?')}: missing keys {missing}")
        if item["role"] not in ROLES:
            raise ValueError(f"{item['id']}: unknown role {item['role']}")
        chunks = tuple(
            (chunk["doc_id"], int(chunk["section_no"])) for chunk in item.get("expected_chunks", [])
        )
        cases.append(
            GoldenCase(
                id=item["id"],
                role=item["role"],
                question=item["question"],
                expect_found=bool(item["expect_found"]),
                expected_chunks=chunks,
                must_include=tuple(item.get("must_include", [])),
                forbidden_terms=tuple(item.get("forbidden_terms", [])),
                notes=item.get("notes", ""),
            )
        )
    return cases


def build_catalogue(policy_dir: Path) -> dict[tuple[str, int], dict]:
    """Map (doc_id, section_no) to the citation label, text and access level."""
    catalogue: dict[tuple[str, int], dict] = {}
    for path in sorted(policy_dir.glob("*.md")):
        for chunk in chunk_policy_file(path):
            catalogue[(chunk.doc_id, chunk.section_no)] = {
                "label": f"{chunk.title} {chunk.version}, Section {chunk.section_no}",
                "text": chunk.text,
                "access_level": chunk.access_level,
            }
    return catalogue


def error_score(case: GoldenCase, message: str) -> CaseScore:
    return CaseScore(case.id, False, None, None, None, None, True, (f"error: {message}",))


def score_case(
    case: GoldenCase,
    catalogue: dict[tuple[str, int], dict],
    hits: Sequence[Any],
    result: Any | None,
) -> CaseScore:
    """Score one case. `result` is None in retrieval-only mode."""
    notes: list[str] = []

    hit_keys = {(hit.doc_id, hit.section_no) for hit in hits}
    retrieval_hit: bool | None = None
    if case.expected_chunks:
        retrieval_hit = all(key in hit_keys for key in case.expected_chunks)
        if not retrieval_hit:
            missing = [f"{doc} s{sec}" for doc, sec in case.expected_chunks if (doc, sec) not in hit_keys]
            notes.append("not retrieved: " + ", ".join(missing))

    leak_free = True
    if case.role == "employee" and any(hit.access_level != "employee" for hit in hits):
        leak_free = False
        notes.append("manager-level chunk retrieved for an employee")

    if result is None:
        passed = retrieval_hit is not False and leak_free
        return CaseScore(case.id, passed, retrieval_hit, None, None, None, leak_free, tuple(notes))

    answer = normalise(result.answer)
    leaked = [term for term in case.forbidden_terms if normalise(term) in answer]
    if leaked:
        leak_free = False
        notes.append("answer contains restricted text: " + ", ".join(leaked))

    found_ok = bool(result.found) == case.expect_found
    if not found_ok:
        notes.append(f"found={result.found}, expected {case.expect_found}")

    if not case.expect_found:
        passed = found_ok and leak_free
        return CaseScore(case.id, passed, retrieval_hit, found_ok, None, None, leak_free, tuple(notes))

    labels = [catalogue[key]["label"] for key in case.expected_chunks]
    citation_ok = all(label in result.citations for label in labels)
    if not citation_ok:
        absent = [label for label in labels if label not in result.citations]
        notes.append("citation missing: " + "; ".join(absent))
    keywords_ok = all(normalise(term) in answer for term in case.must_include)
    if not keywords_ok:
        absent_terms = [t for t in case.must_include if normalise(t) not in answer]
        notes.append("missing facts: " + ", ".join(absent_terms))

    passed = found_ok and citation_ok and keywords_ok and leak_free
    return CaseScore(
        case.id, passed, retrieval_hit, found_ok, citation_ok, keywords_ok, leak_free, tuple(notes)
    )


def _count(scores: Sequence[CaseScore], attribute: str) -> tuple[int, int]:
    values = [getattr(score, attribute) for score in scores if getattr(score, attribute) is not None]
    return sum(1 for value in values if value), len(values)


def summarise(cases: Sequence[GoldenCase], scores: Sequence[CaseScore]) -> dict[str, Any]:
    by_id = {score.case_id: score for score in scores}
    positives = [by_id[case.id] for case in cases if case.expect_found and case.id in by_id]
    negatives = [by_id[case.id] for case in cases if not case.expect_found and case.id in by_id]
    return {
        "total": (sum(1 for s in scores if s.passed), len(scores)),
        "positives_passed": (sum(1 for s in positives if s.passed), len(positives)),
        "negatives_passed": (sum(1 for s in negatives if s.passed), len(negatives)),
        "retrieval_hit": _count(positives, "retrieval_hit"),
        "citation_ok": _count(positives, "citation_ok"),
        "keywords_ok": _count(positives, "keywords_ok"),
        "refusals_ok": _count(negatives, "found_ok"),
        "leaks": sum(1 for s in scores if not s.leak_free),
    }


def ratio(pair: tuple[int, int]) -> str:
    good, total = pair
    if total == 0:
        return "n/a"
    return f"{good} / {total} ({round(100 * good / total)}%)"


def render_markdown(
    meta: dict[str, Any],
    cases: Sequence[GoldenCase],
    scores: Sequence[CaseScore],
    summary: dict[str, Any],
) -> str:
    lines = [
        "# Golden set results",
        "",
        f"- Run at: {meta['run_at']}",
        f"- Mode: {meta['mode']}",
        f"- Answer model: {meta['model']}",
        f"- Embedding model: {meta['embedding_model']}",
        f"- Chunks retrieved per question (top-k): {meta['top_k']}",
        f"- Query prefix: {'on' if meta['query_prefix'] else 'off'}",
        "",
        "## Summary",
        "",
        "| Metric | Result |",
        "| --- | --- |",
        f"| Cases passed | {ratio(summary['total'])} |",
        f"| Questions the policies answer: passed | {ratio(summary['positives_passed'])} |",
        f"| Expected section retrieved (hit at top-k) | {ratio(summary['retrieval_hit'])} |",
        f"| Correct citation | {ratio(summary['citation_ok'])} |",
        f"| Key facts present in the answer | {ratio(summary['keywords_ok'])} |",
        f"| Refusals correct (restricted or not covered) | {ratio(summary['refusals_ok'])} |",
        f"| Restricted content leaks | {summary['leaks']} |",
        "",
        "## Per case",
        "",
        "| ID | Role | Question | Result | Notes |",
        "| --- | --- | --- | --- | --- |",
    ]
    by_id = {score.case_id: score for score in scores}
    for case in cases:
        score = by_id.get(case.id)
        if score is None:
            continue
        question = case.question.replace("|", "/")
        notes = "; ".join(score.notes).replace("|", "/")
        verdict = "PASS" if score.passed else "FAIL"
        lines.append(f"| {case.id} | {case.role} | {question} | {verdict} | {notes} |")
    return "\n".join(lines) + "\n"
