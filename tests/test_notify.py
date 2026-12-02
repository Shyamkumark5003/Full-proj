import pytest

httpx = pytest.importorskip("httpx")

from app import notify  # noqa: E402


def test_events_are_skipped_when_n8n_is_not_configured(monkeypatch):
    called = []
    monkeypatch.setattr(notify, "get_n8n_base_url", lambda: "")
    monkeypatch.setattr(notify.httpx, "post", lambda *args, **kwargs: called.append(1))
    assert notify.send_event("hr-leave-pending", {"a": 1}) is False
    assert called == []


def test_event_is_posted_with_the_secret_header(monkeypatch):
    seen = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

    def fake_post(url, json, headers, timeout):
        seen.update(url=url, json=json, headers=headers, timeout=timeout)
        return FakeResponse()

    monkeypatch.setattr(notify, "get_n8n_base_url", lambda: "http://n8n:5678/")
    monkeypatch.setattr(notify, "get_n8n_webhook_secret", lambda: "s3cret")
    monkeypatch.setattr(notify.httpx, "post", fake_post)
    assert notify.send_event("hr-leave-pending", {"request_id": 5}) is True
    assert seen["url"] == "http://n8n:5678/webhook/hr-leave-pending"
    assert seen["headers"]["X-Webhook-Secret"] == "s3cret"
    assert seen["json"] == {"request_id": 5}
    assert seen["timeout"] <= 5


def test_a_failed_event_never_raises(monkeypatch):
    def broken(*args, **kwargs):
        raise httpx.ConnectError("n8n is down")

    monkeypatch.setattr(notify, "get_n8n_base_url", lambda: "http://n8n:5678")
    monkeypatch.setattr(notify.httpx, "post", broken)
    assert notify.send_event("hr-leave-pending", {}) is False
