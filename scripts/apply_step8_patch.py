"""One-time helper for Step 8: adds the n8n hooks and the notifications tab to existing files.

Run from the project root: python scripts/apply_step8_patch.py
Safe to run twice: a change that is already there is skipped.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def replace(relative_path: str, old: str, new: str) -> None:
    path = ROOT / relative_path
    text = path.read_text(encoding="utf-8")
    if new in text:
        print(f"already done: {relative_path}")
        return
    if text.count(old) != 1:
        sys.exit(f"CANNOT PATCH {relative_path}: expected text found {text.count(old)} times:\n{old}")
    path.write_text(text.replace(old, new), encoding="utf-8")
    print(f"patched:      {relative_path}")


def append(relative_path: str, marker: str, addition: str) -> None:
    path = ROOT / relative_path
    text = path.read_text(encoding="utf-8")
    if marker in text:
        print(f"already done: {relative_path}")
        return
    path.write_text(text.rstrip("\n") + "\n" + addition, encoding="utf-8")
    print(f"appended:     {relative_path}")


# ---------------------------------------------------------------- settings
append(
    "app/config.py",
    "def get_n8n_base_url",
    '''

def get_n8n_base_url() -> str:
    """Where n8n listens. Empty means: do not send events."""
    return os.getenv("N8N_BASE_URL", "")


def get_n8n_webhook_secret() -> str:
    """Secret the service sends to n8n in the X-Webhook-Secret header."""
    return os.getenv("N8N_WEBHOOK_SECRET", "")


def get_internal_api_key() -> str:
    """Key n8n must send to call the internal endpoints of this service."""
    return os.getenv("INTERNAL_API_KEY", "")
''',
)

append(
    ".env.example",
    "INTERNAL_API_KEY",
    "N8N_BASE_URL=http://localhost:5679\nINTERNAL_API_KEY=replace_with_internal_key\n",
)

append(
    "app/audit.py",
    "def add_event",
    '''

def add_event(actor_id: str, action: str, target_type: str, target_id, details: dict | None = None) -> None:
    """Add one event in its own transaction."""
    with get_connection() as conn:
        record_event(conn, actor_id, action, target_type, target_id, details)
''',
)

append(
    "sql/schema.sql",
    "CREATE TABLE IF NOT EXISTS notifications",
    """
-- In-app notifications, written by the n8n workflow and read in the UI.
CREATE TABLE IF NOT EXISTS notifications (
    id           BIGSERIAL PRIMARY KEY,
    recipient_id TEXT NOT NULL,
    request_id   BIGINT,
    message      TEXT NOT NULL,
    is_read      BOOLEAN NOT NULL DEFAULT FALSE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS notifications_recipient_idx ON notifications (recipient_id, is_read);
""",
)

# ---------------------------------------------------------------- leave service: event after saving a request
replace(
    "app/leave/service.py",
    "from app.leave.rules import LEAVE_TYPES, check_leave_request, describe_dates\n",
    "from app.leave.rules import LEAVE_TYPES, check_leave_request, describe_dates\n"
    "from app.notify import send_event\n",
)
replace(
    "app/leave/service.py",
    '''        ).fetchone()[0]

    return {
        "ok": True,
        "request_id": request_id,
        "status": "pending",
''',
    '''        ).fetchone()[0]

    send_event(
        "hr-leave-pending",
        {
            "event": "leave_request_pending",
            "request_id": request_id,
            "employee_id": employee_id,
            "employee_name": summary["name"],
            "manager_id": summary["manager_id"],
            "leave_type": leave_type,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "working_days": check.working_days,
            "reason": reason,
        },
    )
    return {
        "ok": True,
        "request_id": request_id,
        "status": "pending",
''',
)

# ---------------------------------------------------------------- approvals: event after saving a decision
replace(
    "app/leave/approvals.py",
    "    check_decision_input,\n)\n",
    "    check_decision_input,\n)\nfrom app.notify import send_event\n",
)
replace(
    "app/leave/approvals.py",
    'LOCK_SQL = "SELECT manager_id, status FROM leave_requests WHERE id = %s FOR UPDATE"\n',
    '''LOCK_SQL = """
SELECT manager_id, status, employee_id, leave_type, start_date, end_date
FROM leave_requests
WHERE id = %s
FOR UPDATE
"""
''',
)
replace(
    "app/leave/approvals.py",
    "        manager_id, current_status = row\n",
    "        manager_id, current_status, employee_id, leave_type, start_date, end_date = row\n",
)
replace(
    "app/leave/approvals.py",
    '''        conn.execute(DECIDE_SQL, (status, cleaned_reason, actor_id, request_id))

    return {
''',
    '''        conn.execute(DECIDE_SQL, (status, cleaned_reason, actor_id, request_id))

    send_event(
        "hr-leave-decision",
        {
            "event": "leave_request_decided",
            "request_id": request_id,
            "employee_id": employee_id,
            "decided_by": actor_id,
            "decision": status,
            "reason": cleaned_reason or "",
            "leave_type": leave_type,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
        },
    )
    return {
''',
)

# ---------------------------------------------------------------- app: new routes
replace(
    "app/main.py",
    "from app.api.routes import router\n",
    "from app.api.routes import router\nfrom app.api.workflow_routes import router as workflow_router\n",
)
replace(
    "app/main.py",
    "app.include_router(router)\n",
    "app.include_router(router)\napp.include_router(workflow_router)\n",
)

# ---------------------------------------------------------------- UI: notifications tab
replace(
    "app/static/index.html",
    '    <button type="button" class="tab" data-tab="mine">My requests</button>\n',
    '    <button type="button" class="tab" data-tab="mine">My requests</button>\n'
    '    <button type="button" class="tab" data-tab="notifications">Notifications '
    '<span id="notification-count" class="badge" hidden></span></button>\n',
)
replace(
    "app/static/index.html",
    '    <section id="tab-approvals" hidden>\n',
    '''    <section id="tab-notifications" hidden>
      <h2>Notifications</h2>
      <div id="notifications-table"></div>
    </section>

    <section id="tab-approvals" hidden>
''',
)
replace(
    "app/static/app.js",
    '  if (name === "approvals") loadApprovals();\n',
    '  if (name === "approvals") loadApprovals();\n  if (name === "notifications") loadNotifications();\n',
)
replace(
    "app/static/app.js",
    "/* ---------- user switcher ---------- */\n",
    '''/* ---------- notifications (written by the n8n workflow) ---------- */

async function refreshNotificationCount() {
  const badge = byId("notification-count");
  try {
    const items = await api("/api/notifications");
    const unread = items.filter((item) => !item.is_read).length;
    badge.textContent = String(unread);
    badge.hidden = unread === 0;
  } catch (error) {
    badge.hidden = true;
  }
}

async function loadNotifications() {
  const box = byId("notifications-table");
  try {
    const items = await api("/api/notifications");
    const rows = items.map((item) => [
      item.created_at,
      item.request_id ?? "",
      item.message,
      item.is_read ? "read" : "new",
    ]);
    box.replaceChildren(table(["When", "Request", "Message", "Status"], rows));
    if (items.some((item) => !item.is_read)) {
      await api("/api/notifications/read", { method: "POST" });
    }
  } catch (error) {
    showError(box, error);
  }
  refreshNotificationCount();
}

/* ---------- user switcher ---------- */
''',
)
replace(
    "app/static/app.js",
    '  await resetChat();\n  showTab("ask");\n',
    '  await resetChat();\n  refreshNotificationCount();\n  showTab("ask");\n',
)
replace(
    "app/static/app.js",
    "  await switchUser(preferred.employee_id);\n}\n",
    "  await switchUser(preferred.employee_id);\n  setInterval(refreshNotificationCount, 10000);\n}\n",
)
print("done")
