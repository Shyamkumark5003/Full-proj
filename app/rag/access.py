"""Which document access levels each role may read. Deny by default."""

ROLE_ACCESS: dict[str, list[str]] = {
    "employee": ["employee"],
    "manager": ["employee", "manager"],
    "hr_admin": ["employee", "manager"],
}


def allowed_access_levels(role: str) -> list[str]:
    """Return the access levels a role may read. Unknown roles get nothing."""
    return list(ROLE_ACCESS.get(role, []))
