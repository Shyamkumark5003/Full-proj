"""Try the permission-aware search from the terminal.

Usage: python scripts/search_cli.py <role> "<question>"
Roles: employee, manager, hr_admin
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.rag.retrieval import search_policies  # noqa: E402


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 1
    role, question = sys.argv[1], sys.argv[2]
    hits = search_policies(question, role=role, top_k=4)
    print(f"role={role!r}  question={question!r}  hits={len(hits)}\n")
    for rank, hit in enumerate(hits, start=1):
        print(f"{rank}. [{hit.access_level}] {hit.citation}  (score {hit.score:.3f})")
        for line in hit.text.splitlines()[1:]:
            print(f"     {line}")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
