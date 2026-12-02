"""Mock HR system. Reads employee data from data/seed/employees.json."""
import json
from functools import lru_cache
from pathlib import Path

SEED_FILE = Path(__file__).resolve().parents[2] / "data" / "seed" / "employees.json"


@lru_cache(maxsize=1)
def _load_employees() -> dict[str, dict]:
    employees = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    return {employee["employee_id"]: employee for employee in employees}


def get_employee(employee_id: str) -> dict | None:
    """Return a copy of the employee record, or None if the id is unknown."""
    employee = _load_employees().get(employee_id)
    return json.loads(json.dumps(employee)) if employee else None


def list_employees() -> list[dict]:
    """Return every employee without leave balances (safe for the user switcher)."""
    return [
        {"employee_id": e["employee_id"], "name": e["name"], "role": e["role"]}
        for e in _load_employees().values()
    ]
