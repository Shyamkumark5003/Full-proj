"""Tests for the n8n callback endpoints and the notification feed. Database replaced by fakes."""
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from app.api import workflow_routes  # noqa: E402
from app.main import app  # noqa: E402

KEY = {"X-Internal-Key": "internal-secret"}
NOTE = {"recipient_id": "E002", "message": "Karthik requested leave", "request_id": 3}


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(workflow_routes, "get_internal_api_key", lambda: "internal-secret")
    return TestClient(app)


def test_internal_endpoints_need_the_internal_key(client):
    assert client.post("/internal/notifications", json=NOTE).status_code == 401
    wrong = client.post("/internal/notifications", json=NOTE, headers={"X-Internal-Key": "nope"})
    assert wrong.status_code == 401
    # a signed-in user, even the HR admin, cannot use the internal API
    as_user = client.post("/internal/notifications", json=NOTE, headers={"X-User-Id": "E001"})
    assert as_user.status_code == 401


def test_internal_api_is_off_when_no_key_is_configured(monkeypatch):
    monkeypatch.setattr(workflow_routes, "get_internal_api_key", lambda: "")
    response = TestClient(app).post("/internal/notifications", json=NOTE, headers=KEY)
    assert response.status_code == 503


def test_notification_is_stored_for_a_known_recipient(client, monkeypatch):
    saved = {}

    def fake_add(recipient_id, message, request_id=None):
        saved.update(recipient_id=recipient_id, message=message, request_id=request_id)
        return 42

    monkeypatch.setattr(workflow_routes, "add_notification", fake_add)
    response = client.post("/internal/notifications", json=NOTE, headers=KEY)
    assert response.status_code == 200
    assert response.json() == {"ok": True, "id": 42}
    assert saved == {"recipient_id": "E002", "message": "Karthik requested leave", "request_id": 3}


def test_unknown_recipient_is_rejected(client, monkeypatch):
    monkeypatch.setattr(workflow_routes, "add_notification", lambda *args, **kwargs: 1)
    body = dict(NOTE, recipient_id="E999")
    assert client.post("/internal/notifications", json=body, headers=KEY).status_code == 422


def test_notification_input_is_validated(client):
    assert client.post("/internal/notifications", json=dict(NOTE, message=""), headers=KEY).status_code == 422
    too_long = dict(NOTE, message="x" * 501)
    assert client.post("/internal/notifications", json=too_long, headers=KEY).status_code == 422


def test_workflow_can_only_write_workflow_actions_to_the_audit_log(client, monkeypatch):
    monkeypatch.setattr(workflow_routes, "add_event", lambda *args, **kwargs: None)
    for action in ("leave_request_approved", "anything_else"):
        body = {"request_id": 1, "actor_id": "E002", "action": action}
        assert client.post("/internal/audit", json=body, headers=KEY).status_code == 422


def test_audit_event_from_the_workflow_is_stored(client, monkeypatch):
    seen = []
    monkeypatch.setattr(workflow_routes, "add_event", lambda *args: seen.append(args))
    body = {
        "request_id": 7,
        "actor_id": "E002",
        "action": "workflow_decision_logged",
        "details": {"decision": "rejected"},
    }
    response = client.post("/internal/audit", json=body, headers=KEY)
    assert response.status_code == 200
    assert seen == [("E002", "workflow_decision_logged", "leave_request", 7, {"decision": "rejected"})]


def test_notification_feed_belongs_to_the_signed_in_user(client, monkeypatch):
    def fake_list(recipient_id, limit=50):
        return [{"id": 1, "request_id": None, "message": f"for {recipient_id}",
                 "is_read": False, "created_at": "2026-12-02T10:00:00Z"}]

    monkeypatch.setattr(workflow_routes, "list_notifications", fake_list)
    assert client.get("/api/notifications").status_code == 401
    response = client.get("/api/notifications", headers={"X-User-Id": "E004"})
    assert response.json()[0]["message"] == "for E004"


def test_mark_as_read_only_touches_the_signed_in_users_notifications(client, monkeypatch):
    seen = []

    def fake_mark(recipient_id):
        seen.append(recipient_id)
        return 3

    monkeypatch.setattr(workflow_routes, "mark_all_read", fake_mark)
    response = client.post("/api/notifications/read", headers={"X-User-Id": "E002"})
    assert response.json() == {"ok": True, "marked": 3}
    assert seen == ["E002"]
