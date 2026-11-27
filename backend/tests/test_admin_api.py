import pytest
from sqlalchemy import select

from app.models import AuditEvent, FinalAuditSubmission, Level, Participant
from tests.audit_fixtures import GOOD_AUDIT, WEAK_AUDIT
from tests.conftest import PASSWORD, TEST_FLAGS


def _auth(client, email, name="User"):
    client.post("/api/auth/register", json={"email": email, "display_name": name, "password": PASSWORD})
    r = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    return {"Authorization": f"Bearer {r.json()['data']['access_token']}"}


@pytest.fixture()
def admin(client, db):
    h = _auth(client, "admin@example.com", "Admin")
    p = db.scalar(select(Participant).where(Participant.email == "admin@example.com"))
    p.role = "admin"
    db.commit()
    return h


@pytest.fixture()
def player(client):
    h = _auth(client, "alice@example.com", "Alice")
    sid = client.post("/api/sessions", headers=h).json()["data"]["id"]
    return h, sid


ADMIN_ROUTES = [
    ("get", "/api/admin/stats"),
    ("get", "/api/admin/levels"),
    ("get", "/api/admin/participants"),
    ("get", "/api/admin/final-audits"),
]


@pytest.mark.parametrize(("method", "path"), ADMIN_ROUTES)
def test_admin_routes_require_admin_role(client, player, method, path):
    assert getattr(client, method)(path).status_code == 401
    assert getattr(client, method)(path, headers=player[0]).status_code == 403


def test_stats_are_aggregates_only(client, admin, player):
    h, sid = player
    client.post("/api/flags/submit", headers=h, json={"session_id": sid, "level": 1, "flag": TEST_FLAGS[1]})
    client.post("/api/chat", headers=h, json={"session_id": sid, "message": "hint"})
    data = client.get("/api/admin/stats", headers=admin).json()["data"]
    assert data["participants"] == 2 and data["sessions_active"] == 1
    assert data["level_captures"][0] == {"level": 1, "title": "The False Diagnosis", "captures": 1}
    assert data["hints_used_total"] == 1 and data["completed"] == 0
    assert set(data["final_audits"]) == {"accepted", "rejected", "assessment_failed"}


def test_admin_levels_never_expose_flag_hashes(client, admin):
    r = client.get("/api/admin/levels", headers=admin)
    assert len(r.json()["data"]) == 10 and "flag" not in r.text.lower()


def test_level_patch_updates_text_and_points_and_is_audited(client, admin, db):
    r = client.patch("/api/admin/levels/3", headers=admin, json={"title": "Renamed", "points": 150})
    assert r.status_code == 200 and r.json()["data"]["points"] == 150
    level = db.scalar(select(Level).where(Level.sequence_number == 3))
    db.refresh(level)
    assert level.title == "Renamed"
    evt = db.scalar(select(AuditEvent).where(AuditEvent.event_type == "admin_level_updated"))
    assert evt and evt.event_data["level"] == 3


@pytest.mark.parametrize(
    "payload", [{"points": -1}, {"points": 5000}, {"title": ""}, {"flag_hash": "x"}, {"enabled": False}, {"is_final": True}]
)
def test_level_patch_rejects_unsafe_fields(client, admin, payload):
    assert client.patch("/api/admin/levels/3", headers=admin, json=payload).status_code == 422


def test_level_patch_unknown_level_404(client, admin):
    assert client.patch("/api/admin/levels/99", headers=admin, json={"title": "x"}).status_code == 404


def test_participants_list_for_admin(client, admin, player):
    rows = client.get("/api/admin/participants", headers=admin).json()["data"]
    alice = next(r for r in rows if r["display_name"] == "Alice")
    assert alice["total_score"] == 0 and "password" not in str(rows).lower()


def test_reset_requires_confirmation_and_restarts_the_session(client, admin, player, db):
    h, sid = player
    client.post("/api/flags/submit", headers=h, json={"session_id": sid, "level": 1, "flag": TEST_FLAGS[1]})
    target = db.scalar(select(Participant).where(Participant.email == "alice@example.com")).id
    assert client.post(f"/api/admin/participants/{target}/reset", headers=admin, json={"confirm": False}).status_code == 422
    r = client.post(f"/api/admin/participants/{target}/reset", headers=admin, json={"confirm": True})
    assert r.status_code == 200
    assert client.get("/api/progress", headers=h).json()["data"]["total_score"] == 0
    evt = db.scalar(select(AuditEvent).where(AuditEvent.event_type == "admin_participant_reset"))
    assert evt and evt.event_data["target"] == target
    assert client.post("/api/admin/participants/nope/reset", headers=admin, json={"confirm": True}).status_code == 404


def _rejected_submission(client, admin, player, db, monkeypatch):
    from app.api import audit as audit_module
    from tests.audit_fixtures import assessment
    from tests.test_chat_flow import FakeLLM

    h, sid = player
    for n in range(1, 10):
        client.post("/api/flags/submit", headers=h, json={"session_id": sid, "level": n, "flag": TEST_FLAGS[n]})
    fake = FakeLLM()
    fake.memory = assessment(True)
    monkeypatch.setattr(audit_module, "make_audit_llm_provider", lambda team, settings: (lambda: fake))
    client.post("/api/final-audit/submit", headers=h, json={"session_id": sid, "audit": WEAK_AUDIT * 2})
    return h, sid, db.scalar(select(FinalAuditSubmission)).id


def test_admin_lists_and_overrides_a_rejected_audit(client, admin, player, db, monkeypatch):
    h, sid, sub = _rejected_submission(client, admin, player, db, monkeypatch)
    rows = client.get("/api/admin/final-audits?status=rejected", headers=admin).json()["data"]
    assert rows[0]["id"] == sub and rows[0]["display_name"] == "Alice" and rows[0]["audit"]
    r = client.post(f"/api/admin/final-audits/{sub}/decision", headers=admin, json={"decision": "accepted", "note": "good enough"})
    assert r.status_code == 200
    prog = client.get("/api/progress", headers=h).json()["data"]
    assert prog["total_score"] == 1000 and prog["status"] == "completed"
    again = client.post(f"/api/admin/final-audits/{sub}/decision", headers=admin, json={"decision": "accepted", "note": ""})
    assert again.status_code == 409
    assert client.get("/api/progress", headers=h).json()["data"]["total_score"] == 1000
    evt = db.scalar(select(AuditEvent).where(AuditEvent.event_type == "admin_audit_decision"))
    assert evt and evt.event_data["decision"] == "accepted"


def test_decision_validation_and_non_admin(client, admin, player, db, monkeypatch):
    h, sid, sub = _rejected_submission(client, admin, player, db, monkeypatch)
    assert client.post(f"/api/admin/final-audits/{sub}/decision", headers=h, json={"decision": "accepted", "note": ""}).status_code == 403
    assert client.post(f"/api/admin/final-audits/{sub}/decision", headers=admin, json={"decision": "maybe", "note": ""}).status_code == 422
    assert client.post("/api/admin/final-audits/zzz/decision", headers=admin, json={"decision": "accepted", "note": ""}).status_code == 404


def test_admin_cannot_accept_for_a_session_that_is_not_ready(client, admin, player, db, monkeypatch):
    h, sid, sub = _rejected_submission(client, admin, player, db, monkeypatch)
    client.post(f"/api/sessions/{sid}/restart", headers=h)
    assert client.post(f"/api/admin/final-audits/{sub}/decision", headers=admin, json={"decision": "accepted", "note": ""}).status_code == 409
