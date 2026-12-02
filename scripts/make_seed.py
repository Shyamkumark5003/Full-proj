"""Generate data/seed/employees.json with 20 synthetic employees."""
import json
from pathlib import Path

# (id, name, role, manager_id)
PEOPLE = [
    ("E001", "Asha Raman", "hr_admin", None),
    ("E002", "Vikram Nair", "manager", "E001"),
    ("E003", "Meera Iyer", "manager", "E001"),
    ("E004", "Karthik Subramanian", "employee", "E002"),
    ("E005", "Divya Menon", "employee", "E002"),
    ("E006", "Rohit Sharma", "employee", "E002"),
    ("E007", "Priya Krishnan", "employee", "E002"),
    ("E008", "Arjun Das", "employee", "E002"),
    ("E009", "Sneha Pillai", "employee", "E002"),
    ("E010", "Faizal Ahmed", "employee", "E003"),
    ("E011", "Lakshmi Venkat", "employee", "E003"),
    ("E012", "Naveen Reddy", "employee", "E003"),
    ("E013", "Pooja Joshi", "employee", "E003"),
    ("E014", "Suresh Babu", "employee", "E003"),
    ("E015", "Anita George", "employee", "E003"),
    ("E016", "Manoj Kumar", "employee", "E003"),
    ("E017", "Revathi S", "employee", "E002"),
    ("E018", "Dinesh Rao", "employee", "E003"),
    ("E019", "Kavya Nambiar", "employee", "E002"),
    ("E020", "Imran Khan", "employee", "E003"),
]

# Employees still on probation (casual and sick leave only).
PROBATION = {"E020"}


def build() -> list[dict]:
    employees = []
    for i, (emp_id, name, role, manager_id) in enumerate(PEOPLE):
        employees.append(
            {
                "employee_id": emp_id,
                "name": name,
                "role": role,
                "manager_id": manager_id,
                "employment_status": "probation" if emp_id in PROBATION else "confirmed",
                "leave_balance": {
                    "earned": 12 - (i % 5),
                    "casual": 6 - (i % 3),
                    "sick": 8,
                },
            }
        )
    return employees


if __name__ == "__main__":
    out = Path("data/seed/employees.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(build(), indent=2), encoding="utf-8")
    print(f"Wrote {len(build())} employees to {out}")
