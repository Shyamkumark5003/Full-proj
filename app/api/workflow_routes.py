"""Endpoints for the n8n workflow (internal key) and the notification feed (signed-in users)."""
from __future__ import annotations

import hmac
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, get_current_user
from app.audit import add_event
from app.config import get_internal_api_key
from app.hr_api.client import get_employee
from app.notifications import add_notification, list_notifications, mark_all_read

router = APIRouter()


def require_internal_key(x_internal_key: str | None = Header(default=None)) -> None:
    """Only the workflow engine knows this key. A normal user header is not enough."""
    expected = get_internal_api_key()
    if not expected:
        raise HTTPException(status_code=503, detail="Internal API is not configured.")
    if not x_internal_key or not hmac.compare_digest(x_internal_key.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Invalid internal key.")


class NotificationIn(BaseModel):
    recipient_id: str = Field(min_length=1, max_length=20)
    message: str = Field(min_length=1, max_length=500)
    request_id: int | None = None


class AuditIn(BaseModel):
    request_id: int
    actor_id: str = Field(min_length=1, max_length=20)
    # Only workflow actions are accepted, so the workflow cannot forge approvals in the log.
    action: Literal["workflow_manager_notified", "workflow_decision_logged"]
    details: dict = Field(default_factory=dict)


@router.post("/internal/notifications", dependencies=[Depends(require_internal_key)])
def internal_add_notification(body: NotificationIn) -> dict:
    if get_employee(body.recipient_id) is None:
        raise HTTPException(status_code=422, detail="Unknown recipient.")
    notification_id = add_notification(body.recipient_id, body.message, body.request_id)
    return {"ok": True, "id": notification_id}


@router.post("/internal/audit", dependencies=[Depends(require_internal_key)])
def internal_add_audit_event(body: AuditIn) -> dict:
    add_event(body.actor_id, body.action, "leave_request", body.request_id, body.details)
    return {"ok": True}


@router.get("/api/notifications")
def notifications(user: CurrentUser = Depends(get_current_user)) -> list[dict]:
    return list_notifications(user.employee_id)


@router.post("/api/notifications/read")
def notifications_read(user: CurrentUser = Depends(get_current_user)) -> dict:
    return {"ok": True, "marked": mark_all_read(user.employee_id)}
