"""Create a pending leave request without the LLM (to test the rules and the database).

Usage:
  python scripts/leave_request_cli.py balance <employee_id>
  python scripts/leave_request_cli.py request <employee_id> <earned|casual|sick> \
      <start YYYY-MM-DD> <end YYYY-MM-DD> "<reason>"
"""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.leave.service import create_pending_request, get_leave_summary  # noqa: E402


def main() -> int:
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "balance":
        print(json.dumps(get_leave_summary(args[1]), indent=2))
        return 0
    if len(args) == 6 and args[0] == "request":
        _, employee_id, leave_type, start, end, reason = args
        result = create_pending_request(
            employee_id,
            leave_type,
            date.fromisoformat(start),
            date.fromisoformat(end),
            reason,
        )
        print(json.dumps(result, indent=2))
        return 0 if result["ok"] else 2
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
