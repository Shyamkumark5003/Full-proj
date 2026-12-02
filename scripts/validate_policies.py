"""Validate the synthetic policy documents in data/policies/.

Checks front matter, access levels, section and clause numbering, and
the minimum counts required by the capstone brief.
Run from the project root: python scripts/validate_policies.py
"""
import re
import sys
from pathlib import Path

POLICY_DIR = Path("data/policies")
REQUIRED_KEYS = ["doc_id", "title", "version", "effective_date", "access_level"]
ACCESS_LEVELS = {"employee", "manager"}
MIN_DOCS = 10
MIN_MANAGER_DOCS = 3

SECTION_RE = re.compile(r"^## Section (\d+): (.+)$")
CLAUSE_RE = re.compile(r"^(\d+)\.(\d+) (.+)$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_front_matter(text: str) -> tuple[dict, str]:
    parts = text.split("---", 2)
    if len(parts) < 3 or parts[0].strip():
        raise ValueError("missing front matter")
    meta = {}
    for line in parts[1].strip().splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    return meta, parts[2]


def check_document(path: Path) -> tuple[dict, list[str], int, int]:
    errors: list[str] = []
    meta, body = parse_front_matter(path.read_text(encoding="utf-8"))

    for key in REQUIRED_KEYS:
        if not meta.get(key):
            errors.append(f"missing front matter key: {key}")
    if meta.get("doc_id") and meta["doc_id"] != path.stem:
        errors.append("doc_id does not match file name")
    if meta.get("access_level") not in ACCESS_LEVELS:
        errors.append(f"access_level must be one of {sorted(ACCESS_LEVELS)}")
    if meta.get("effective_date") and not DATE_RE.match(meta["effective_date"]):
        errors.append("effective_date must be YYYY-MM-DD")

    section_no = 0
    clause_no = 0
    sections = 0
    clauses = 0
    for line in body.splitlines():
        sec = SECTION_RE.match(line)
        if sec:
            section_no += 1
            sections += 1
            clause_no = 0
            if int(sec.group(1)) != section_no:
                errors.append(f"section number out of order: {line}")
            continue
        cl = CLAUSE_RE.match(line)
        if cl:
            clause_no += 1
            clauses += 1
            if int(cl.group(1)) != section_no or int(cl.group(2)) != clause_no:
                errors.append(f"clause number out of order: {line[:40]}")
    if sections == 0:
        errors.append("no sections found")
    return meta, errors, sections, clauses


def main() -> int:
    files = sorted(POLICY_DIR.glob("*.md"))
    all_errors: list[str] = []
    manager_docs = 0

    print(f"{'file':42} {'ver':4} {'access':9} {'sections':8} {'clauses':7}")
    print("-" * 74)
    for path in files:
        try:
            meta, errors, sections, clauses = check_document(path)
        except ValueError as exc:
            all_errors.append(f"{path.name}: {exc}")
            continue
        if meta.get("access_level") == "manager":
            manager_docs += 1
        print(
            f"{path.name:42} {meta.get('version', '?'):4} "
            f"{meta.get('access_level', '?'):9} {sections:<8} {clauses:<7}"
        )
        all_errors.extend(f"{path.name}: {e}" for e in errors)

    if len(files) < MIN_DOCS:
        all_errors.append(f"need at least {MIN_DOCS} documents, found {len(files)}")
    if manager_docs < MIN_MANAGER_DOCS:
        all_errors.append(
            f"need at least {MIN_MANAGER_DOCS} manager-only documents, found {manager_docs}"
        )

    print("-" * 74)
    print(f"documents: {len(files)}  manager-only: {manager_docs}")
    if all_errors:
        print("\nPROBLEMS FOUND:")
        for err in all_errors:
            print(f"  - {err}")
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
