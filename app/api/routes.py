"""HTTP API of the HR Policy and Leave Assistant."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException

from app.agent.leave_agent import run_turn
from app.agent.service import answer_question
from app.api.chat_history import trim_history
from app.api.deps import CurrentUser, get_current_user, require_roles
from app.api.schemas import AskRequest, ChatRequest, DecisionRequest
from app.audit import list_audit_events
from app.hr_api.client import get_employee, list_employees
from app.leave.approvals import decide_request, list_my_requests, list_pending
from app.leave.service import get_leave_summary

logger = logging.getLogger(__name__)
router = APIRouter()

# Chat history lives on the server so a caller cannot forge tool results
# (for example a fake "checked" request) to skip the confirmation step.
_CHATS: dict[str, list[dict]] = {}

DECISION_ERROR_STATUS = {
    "not_your_request": 403,
    "not_found": 404,
    "already_decided": 409,
    "reason_required": 422,
    "invalid_decision": 422,
    "unknown_actor": 401,
}


@router.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}


@router.get("/api/users")
def users() -> list[dict]:
    """Names and roles for the user switcher. No balances, no managers."""
    return list_employees()


@router.get("/api/me")
def me(user: CurrentUser = Depends(get_current_user)) -> dict:
    return {"employee_id": user.employee_id, "name": user.name, "role": user.role}


@router.post("/api/ask")
def ask(body: AskRequest, user: CurrentUser = Depends(get_current_user)) -> dict:
    try:
        result = answer_question(body.question, role=user.role)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    logger.info(
        "ask user=%s role=%s found=%s reason=%s question_chars=%d",
        user.employee_id, user.role, result.found, result.reason, len(body.question),
    )
    return result.model_dump()


@router.post("/api/leave/chat")
def leave_chat(body: ChatRequest, user: CurrentUser = Depends(get_current_user)) -> dict:
    history = _CHATS.get(user.employee_id, [])
    try:
        reply, new_history = run_turn(user.employee_id, history, body.message)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _CHATS[user.employee_id] = trim_history(new_history)
    logger.info("leave_chat user=%s message_chars=%d", user.employee_id, len(body.message))
    return {"reply": reply}


@router.post("/api/leave/chat/reset")
def leave_chat_reset(user: CurrentUser = Depends(get_current_user)) -> dict:
    _CHATS.pop(user.employee_id, None)
    return {"ok": True}


@router.get("/api/leave/balance")
def leave_balance(user: CurrentUser = Depends(get_current_user)) -> dict:
    return get_leave_summary(user.employee_id)


@router.get("/api/leave/requests")
def leave_requests(user: CurrentUser = Depends(get_current_user)) -> list[dict]:
    return list_my_requests(user.employee_id)


@router.get("/api/approvals/pending")
def approvals_pending(
    user: CurrentUser = Depends(require_roles("manager", "hr_admin")),
) -> list[dict]:
    return list_pending(user.employee_id)


@router.post("/api/approvals/{request_id}/decision")
def approvals_decide(
    request_id: int, body: DecisionRequest, user: CurrentUser = Depends(get_current_user)
) -> dict:
    # Any signed-in user may try, so a wrong attempt is refused AND logged in the audit trail.
    result = decide_request(request_id, user.employee_id, body.decision, body.reason)
    if not result["ok"]:
        status = DECISION_ERROR_STATUS.get(result["error_code"], 400)
        raise HTTPException(status_code=status, detail=result["error"])
    logger.info(
        "decision request=%s by=%s decision=%s", request_id, user.employee_id, body.decision
    )
    return result


@router.get("/api/audit")
def audit(
    request_id: int | None = None,
    user: CurrentUser = Depends(require_roles("hr_admin")),
) -> list[dict]:
    return list_audit_events(request_id)


# ---- Mock HR system (stands in for the client's HR API) ----------------------------


def _can_read_employee(user: CurrentUser, employee: dict) -> bool:
    return (
        user.role == "hr_admin"
        or user.employee_id == employee["employee_id"]
        or employee.get("manager_id") == user.employee_id
    )


def _employee_for(user: CurrentUser, employee_id: str) -> dict:
    employee = get_employee(employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found.")
    if not _can_read_employee(user, employee):
        raise HTTPException(status_code=403, detail="Not allowed for your role.")
    return employee


@router.get("/mock-hr/employees")
def mock_hr_employees(user: CurrentUser = Depends(require_roles("hr_admin"))) -> list[dict]:
    return [get_employee(item["employee_id"]) for item in list_employees()]


@router.get("/mock-hr/employees/{employee_id}")
def mock_hr_employee(employee_id: str, user: CurrentUser = Depends(get_current_user)) -> dict:
    return _employee_for(user, employee_id)


@router.get("/mock-hr/employees/{employee_id}/leave-balance")
def mock_hr_leave_balance(
    employee_id: str, user: CurrentUser = Depends(get_current_user)
) -> dict:
    employee = _employee_for(user, employee_id)
    return {"employee_id": employee_id, "leave_balance": employee["leave_balance"]}
