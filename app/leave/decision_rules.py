"""Rules for manager decisions on leave requests. Pure functions: no database."""
from __future__ import annotations

MIN_REJECT_REASON_CHARS = 5
MAX_REASON_CHARS = 300


class DecisionError(Exception):
    """A decision that is not allowed. Carries a short code for the caller."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message

    def as_dict(self) -> dict:
        return {"ok": False, "error_code": self.code, "error": self.message}


def check_decision_input(decision: str, reason: str | None) -> tuple[str, str | None]:
    """Return (new_status, cleaned_reason). A rejection must carry a written reason."""
    if decision not in ("approve", "reject"):
        raise DecisionError("invalid_decision", "Decision must be 'approve' or 'reject'.")
    cleaned = (reason or "").strip()[:MAX_REASON_CHARS]
    if decision == "reject" and len(cleaned) < MIN_REJECT_REASON_CHARS:
        raise DecisionError(
            "reason_required",
            f"A rejection needs a written reason (at least {MIN_REJECT_REASON_CHARS} characters).",
        )
    return ("approved" if decision == "approve" else "rejected"), (cleaned or None)


def authorise_decision(actor_id: str, request_manager_id: str, current_status: str) -> None:
    """Only the assigned manager may decide, and only while the request is pending."""
    if actor_id != request_manager_id:
        raise DecisionError(
            "not_your_request", "Only the assigned manager can decide this request."
        )
    if current_status != "pending":
        raise DecisionError("already_decided", f"This request is already {current_status}.")
