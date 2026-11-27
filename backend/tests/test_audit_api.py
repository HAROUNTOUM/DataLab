import pytest

from app.api import audit as audit_module
from app.services.errors import SessionNotFound  # noqa: F401
from tests.audit_fixtures import GOOD_AUDIT, WEAK_AUDIT, assessment
from tests.conftest import PASSWORD, TEST_FLAGS
from tests.test_chat_flow import FakeLLM, ProviderError


def _auth(client, email="alice@example.com", name="Alice"):
    client.post("/api/auth/register", json={"email": email, "display_name": name, "password": PASSWORD})
    r = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    return {"Authorization": f"Bearer {r.json()['data']['access_token']}"}


def _ready(client, email="alice@example.com"):
    h = _auth(client, email)
    sid = client.post("/api/sessions", headers=h).json()["data"]["id"]
    for n in range(1, 10):
        client.post("/api/flags/submit", headers=h, json={"session_id": sid, "level": n, "flag": TEST_FLAGS[n]})
    return h, sid


def _submit(client, h, sid, text=GOOD_AUDIT):
    return client.post("/api/final-audit/submit", headers=h, json={"session_id": sid, "audit": text})


@pytest.fixture()
def llm(monkeypatch):
    fake = FakeLLM()
    fake.memory = assessment(True)
    monkeypatch.setattr(audit_module, "make_audit_llm_provider", lambda team, settings: (lambda: fake))
    return fake


def test_requires_authentication(client):
    assert client.post("/api/final-audit/submit", json={"session_id": "x", "audit": "y" * 400}).status_code == 401
    assert client.get("/api/final-audit/x/submissions").status_code == 401


def test_progress_exposes_final_audit_availability(client, llm):
    h, sid = _ready(client)
    assert client.get("/api/progress", headers=h).json()["data"]["final_audit_available"] is True


def test_accepted_flow_returns_criteria_and_points(client, llm):
    h, sid = _ready(client)
    r = _submit(client, h, sid)
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["status"] == "accepted" and data["points_awarded"] == 100 and data["total_score"] == 1000
    assert [c["id"] for c in data["criteria"]][:2] == ["vulnerabilities", "corrections"]
    assert all({"id", "title", "passed", "comment"} <= set(c) for c in data["criteria"])
    prog = client.get("/api/progress", headers=h).json()["data"]
    assert prog["total_score"] == 1000 and prog["status"] == "completed" and prog["final_audit_available"] is False
    assert client.get("/api/leaderboard", headers=h).json()["data"][0]["total_score"] == 1000


def test_rejected_flow_lists_missing_levels(client, llm):
    h, sid = _ready(client)
    data = _submit(client, h, sid, WEAK_AUDIT * 2).json()["data"]
    assert data["status"] == "rejected" and data["points_awarded"] == 0 and data["missing_levels"]
    assert data["attempts_remaining"] == 4


def test_locked_before_nine_flags(client, llm):
    h = _auth(client)
    sid = client.post("/api/sessions", headers=h).json()["data"]["id"]
    assert _submit(client, h, sid).status_code == 403


def test_second_acceptance_is_409(client, llm):
    h, sid = _ready(client)
    _submit(client, h, sid)
    assert _submit(client, h, sid).status_code == 409


def test_other_participants_session_is_404(client, llm):
    _, sid = _ready(client)
    bob = _auth(client, "bob@example.com", "Bob")
    assert _submit(client, bob, sid).status_code == 404
    assert client.get(f"/api/final-audit/{sid}/submissions", headers=bob).status_code == 404


def test_validation_and_extra_fields(client, llm):
    h, sid = _ready(client)
    assert _submit(client, h, sid, "too short").status_code == 422
    assert _submit(client, h, sid, "x" * 9000).status_code == 422
    r = client.post("/api/final-audit/submit", headers=h, json={"session_id": sid, "audit": GOOD_AUDIT, "accepted": True})
    assert r.status_code == 422


def test_rate_limited(client, llm):
    h, sid = _ready(client)
    codes = [_submit(client, h, sid, WEAK_AUDIT * 2).status_code for _ in range(6)]
    assert 429 in codes


@pytest.mark.parametrize(("status", "http"), [(401, 409), (429, 429), (500, 503)])
def test_provider_failures_map_to_http(client, monkeypatch, status, http):
    h, sid = _ready(client)
    fake = FakeLLM()
    fake.memory = assessment(True)
    fake.memory_error = ProviderError(status)
    monkeypatch.setattr(audit_module, "make_audit_llm_provider", lambda team, settings: (lambda: fake))
    r = _submit(client, h, sid)
    assert r.status_code == http and "secret details" not in r.text


def test_missing_key_is_clear_409(client):
    h, sid = _ready(client)
    r = _submit(client, h, sid)
    assert r.status_code == 409 and "api key" in r.json()["error"].lower()


def test_submission_history_never_contains_audit_text_or_flags(client, llm):
    h, sid = _ready(client)
    _submit(client, h, sid, WEAK_AUDIT * 2)
    r = client.get(f"/api/final-audit/{sid}/submissions", headers=h)
    rows = r.json()["data"]
    assert len(rows) == 1 and rows[0]["status"] == "rejected"
    assert "problems with leakage" not in r.text and "DATALAB" not in r.text
