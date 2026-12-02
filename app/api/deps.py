"""Who is calling? Demo identity: the UI sends the selected user id.

The role is NEVER taken from the request. It always comes from the HR record,
so a caller cannot promote themselves by sending a different role.
In production this would be replaced by real sign-in (SSO or JWT).
"""
from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException

from app.hr_api.client import get_employee


@dataclass(frozen=True)
class CurrentUser:
    employee_id: str
    name: str
    role: str


def get_current_user(x_user_id: str | None = Header(default=None)) -> CurrentUser:
    if not x_user_id or not x_user_id.strip():
        raise HTTPException(status_code=401, detail="Missing X-User-Id header.")
    employee = get_employee(x_user_id.strip())
    if employee is None:
        raise HTTPException(status_code=401, detail="Unknown user.")
    return CurrentUser(employee["employee_id"], employee["name"], employee["role"])


def require_roles(*roles: str):
    def checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Not allowed for your role.")
        return user

    return checker
