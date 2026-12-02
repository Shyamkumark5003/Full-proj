"""Ask the HR assistant a question from the terminal.

Usage: python scripts/ask_cli.py <role> "<question>"
Roles: employee, manager, hr_admin
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.agent.service import answer_question  # noqa: E402


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 1
    role, question = sys.argv[1], sys.argv[2]
    result = answer_question(question, role=role)
    print(f"role={role!r}  question={question!r}\n")
    print(f"found:   {result.found}")
    print(f"reason:  {result.reason}")
    print(f"answer:  {result.answer}")
    for citation in result.citations:
        print(f"source:  {citation}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
