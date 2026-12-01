from app.models import Participant
from app.security import hash_password
from tests.conftest import PASSWORD


def make_admin(db, email="boss@example.com"):
    db.add(Participant(email=email, display_name="Boss", password_hash=hash_password(PASSWORD), role="admin"))
    db.commit()


def test_there_is_no_registration(client):
    r = client.post("/api/auth/register", json={"email": "a@b.com", "display_name": "A", "password": PASSWORD})
    assert r.status_code in (404, 405)


def test_admin_logs_in_and_the_envelope_shape_holds(client, db):
    make_admin(db)
    login = client.post("/api/auth/login", json={"email": "boss@example.com", "password": PASSWORD})
    assert login.status_code == 200 and login.json()["data"]["token_type"] == "bearer"
    assert set(login.json()) == {"success", "data", "error"} and PASSWORD not in login.text


def test_bad_credentials_and_non_admins_get_the_same_refusal(client, db):
    make_admin(db)
    db.add(Participant(email="p@example.com", display_name="P", password_hash=hash_password(PASSWORD), role="player"))
    db.commit()
    bad = client.post("/api/auth/login", json={"email": "boss@example.com", "password": "wrong-wrong-1"})
    player = client.post("/api/auth/login", json={"email": "p@example.com", "password": PASSWORD})
    assert bad.status_code == player.status_code == 401 and bad.json() == player.json()


def test_a_player_row_can_never_log_in_with_a_password(client, db):
    db.add(Participant(email="player-1@players.invalid", display_name="P", password_hash="!", role="player"))
    db.commit()
    r = client.post("/api/auth/login", json={"email": "player-1@players.invalid", "password": "!"})
    assert r.status_code in (401, 422)


def test_protected_routes_reject_missing_and_invalid_tokens(client):
    assert client.get("/api/play/session").status_code == 401
    assert client.get("/api/play/session", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_login_is_rate_limited(client, db):
    make_admin(db)
    codes = [client.post("/api/auth/login", json={"email": "boss@example.com", "password": "wrong-wrong-1"}).status_code for _ in range(15)]
    assert 429 in codes


def test_security_headers_are_set(client):
    r = client.get("/health")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
