from sqlalchemy import select

from app.models import AuditEvent
from tests.conftest import PASSWORD


def _auth(client, email="alice@example.com", name="Alice"):
    client.post("/api/auth/register", json={"email": email, "display_name": name, "password": PASSWORD})
    r = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    return {"Authorization": f"Bearer {r.json()['data']['access_token']}"}


def _seed_memory(db, email):
    from app.memory.schemas import MemoryObservation, sanitize
    from app.memory.service import save_observation
    from app.models import Participant
    from app.services.sessions import get_or_create_active_session

    p = db.scalar(select(Participant).where(Participant.email == email))
    s = get_or_create_active_session(db, p.id)
    save_observation(db, p.id, s.id, 1, sanitize(MemoryObservation(hypothesis=f"idea of {email}", demonstrated_concepts=["leakage"])))


def test_requires_auth(client):
    assert client.get("/api/memory").status_code == 401
    assert client.delete("/api/memory").status_code == 401


def test_get_memory_is_scoped_to_the_caller(client, db):
    a, b = _auth(client, "alice@example.com", "Alice"), _auth(client, "bob@example.com", "Bob")
    client.post("/api/sessions", headers=a)
    client.post("/api/sessions", headers=b)
    _seed_memory(db, "alice@example.com")
    mine = client.get("/api/memory", headers=a)
    theirs = client.get("/api/memory", headers=b)
    assert "idea of alice@example.com" in mine.text and mine.json()["data"]["learning"]["strengths"] == ["leakage"]
    assert "alice" not in theirs.text.lower() and theirs.json()["data"]["investigations"] == []


def test_memory_view_marks_capture_from_database_not_notes(client, db):
    a = _auth(client)
    client.post("/api/sessions", headers=a)
    _seed_memory(db, "alice@example.com")
    inv = client.get("/api/memory", headers=a).json()["data"]["investigations"][0]
    assert inv["level"] == 1 and inv["flag_captured"] is False


def test_delete_memory_clears_and_audits(client, db):
    a = _auth(client)
    client.post("/api/sessions", headers=a)
    _seed_memory(db, "alice@example.com")
    assert client.delete("/api/memory", headers=a).status_code == 200
    data = client.get("/api/memory", headers=a).json()["data"]
    assert data["investigations"] == [] and data["learning"]["strengths"] == []
    assert db.scalar(select(AuditEvent).where(AuditEvent.event_type == "memory_cleared"))
