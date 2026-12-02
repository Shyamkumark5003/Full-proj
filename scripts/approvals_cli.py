"""Manager decisions and the audit trail from the terminal.

Usage:
  python scripts/approvals_cli.py pending <manager_id>
  python scripts/approvals_cli.py mine <employee_id>
  python scripts/approvals_cli.py approve <manager_id> <request_id>
  python scripts/approvals_cli.py reject <manager_id> <request_id> "<reason>"
  python scripts/approvals_cli.py audit [<request_id>]
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.audit import list_audit_events  # noqa: E402
from app.leave.approvals import decide_request, list_my_requests, list_pending  # noqa: E402


def show(data) -> None:
    print(json.dumps(data, indent=2, default=str))


def main() -> int:
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "pending":
        show(list_pending(args[1]))
        return 0
    if len(args) == 2 and args[0] == "mine":
        show(list_my_requests(args[1]))
        return 0
    if len(args) == 3 and args[0] == "approve":
        result = decide_request(int(args[2]), args[1], "approve")
        show(result)
        return 0 if result["ok"] else 2
    if len(args) in (3, 4) and args[0] == "reject":
        reason = args[3] if len(args) == 4 else None
        result = decide_request(int(args[2]), args[1], "reject", reason)
        show(result)
        return 0 if result["ok"] else 2
    if args and args[0] == "audit" and len(args) <= 2:
        show(list_audit_events(args[1] if len(args) == 2 else None))
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
