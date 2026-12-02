"""Chat with the leave assistant as one employee.

Usage: python scripts/leave_chat_cli.py <employee_id>
Type 'quit' to stop.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.agent.leave_agent import run_turn  # noqa: E402
from app.hr_api.client import get_employee  # noqa: E402


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    employee = get_employee(sys.argv[1])
    if employee is None:
        print("Unknown employee id.")
        return 1

    print(f"Signed in as {employee['name']} ({employee['employee_id']}). Type 'quit' to stop.\n")
    history: list[dict] = []
    while True:
        try:
            text = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if text.lower() in {"quit", "exit"}:
            break
        if not text:
            continue
        reply, history = run_turn(employee["employee_id"], history, text)
        print(f"assistant> {reply}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
