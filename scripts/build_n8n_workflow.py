"""Write n8n/hr_leave_workflow.json (the workflow you import into n8n).

Run from the project root:
  python scripts/build_n8n_workflow.py <api-address> <output-file>
Examples:
  python scripts/build_n8n_workflow.py http://app:8010 n8n/hr_leave_workflow.json
  python scripts/build_n8n_workflow.py http://host.docker.internal:8010 n8n/hr_leave_workflow.local-dev.json
The address is how n8n reaches this service (app:8010 inside Docker Compose).
"""
import json
import sys
import uuid
from pathlib import Path

DEFAULT_OUT = Path(__file__).resolve().parent.parent / "n8n" / "hr_leave_workflow.json"
API_BASE = sys.argv[1] if len(sys.argv) > 1 else "http://app:8010"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_OUT


def webhook(name: str, path: str, position: list[int]) -> dict:
    return {
        "parameters": {
            "httpMethod": "POST",
            "path": path,
            "authentication": "headerAuth",
            "responseMode": "onReceived",
            "options": {},
        },
        "id": str(uuid.uuid4()),
        "name": name,
        "type": "n8n-nodes-base.webhook",
        "typeVersion": 2,
        "position": position,
        "webhookId": str(uuid.uuid4()),
    }


def post(name: str, endpoint: str, body: str, position: list[int]) -> dict:
    return {
        "parameters": {
            "method": "POST",
            "url": API_BASE + endpoint,
            "authentication": "genericCredentialType",
            "genericAuthType": "httpHeaderAuth",
            "sendBody": True,
            "specifyBody": "json",
            "jsonBody": body,
            "options": {"timeout": 10000},
        },
        "id": str(uuid.uuid4()),
        "name": name,
        "type": "n8n-nodes-base.httpRequest",
        "typeVersion": 4.2,
        "position": position,
    }


def link(node: str) -> dict:
    return {"node": node, "type": "main", "index": 0}


PENDING = "$('Leave request pending').item.json.body"

NOTIFY_MANAGER = (
    "={{ JSON.stringify({ "
    f"recipient_id: {PENDING}.manager_id, request_id: {PENDING}.request_id, "
    f"message: {PENDING}.employee_name + ' requested ' + {PENDING}.working_days + "
    f"' working day(s) of ' + {PENDING}.leave_type + ' leave (' + {PENDING}.start_date + "
    f"' to ' + {PENDING}.end_date + '). Reason: ' + {PENDING}.reason "
    "}) }}"
)
LOG_NOTIFIED = (
    "={{ JSON.stringify({ "
    f"request_id: {PENDING}.request_id, actor_id: 'n8n-workflow', "
    f"action: 'workflow_manager_notified', details: {{ recipient: {PENDING}.manager_id }} "
    "}) }}"
)
LOG_DECISION = (
    "={{ JSON.stringify({ request_id: $json.body.request_id, actor_id: $json.body.decided_by, "
    "action: 'workflow_decision_logged', details: { decision: $json.body.decision, "
    "reason: $json.body.reason, employee_id: $json.body.employee_id } }) }}"
)
NOTIFY_EMPLOYEE = (
    "={{ JSON.stringify({ recipient_id: $json.body.employee_id, request_id: $json.body.request_id, "
    "message: 'Your ' + $json.body.leave_type + ' leave request (' + $json.body.start_date + "
    "' to ' + $json.body.end_date + ') was ' + $json.body.decision + ' by ' + "
    "$json.body.decided_by + '.' + ($json.body.reason ? ' Reason: ' + $json.body.reason : '') "
    "}) }}"
)

WORKFLOW = {
    "name": "HR leave events",
    "nodes": [
        webhook("Leave request pending", "hr-leave-pending", [0, 0]),
        post("Notify manager", "/internal/notifications", NOTIFY_MANAGER, [300, 0]),
        post("Log manager notified", "/internal/audit", LOG_NOTIFIED, [600, 0]),
        webhook("Leave request decided", "hr-leave-decision", [0, 300]),
        post("Write decision to audit log", "/internal/audit", LOG_DECISION, [300, 240]),
        post("Notify employee", "/internal/notifications", NOTIFY_EMPLOYEE, [300, 400]),
    ],
    "connections": {
        "Leave request pending": {"main": [[link("Notify manager")]]},
        "Notify manager": {"main": [[link("Log manager notified")]]},
        "Leave request decided": {
            "main": [[link("Write decision to audit log"), link("Notify employee")]]
        },
    },
    "pinData": {},
    "settings": {"executionOrder": "v1"},
}

if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(WORKFLOW, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT} with {len(WORKFLOW['nodes'])} nodes")
