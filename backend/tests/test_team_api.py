import httpx
import pytest
from sqlalchemy import select, text

from app.api import team as team_module
from app.llm.client import KeyCheckResult
from app.models import Team
from tests.conftest import PASSWORD

KEY_A = "tr_live_AAAA1111BBBB2222"
KEY_B = "tr_live_CCCC3333DDDD4444"


def _auth(client, email, name):
    client.post(
        "/api/auth/register",
        json={"email": email, "display_name": name, "password": PASSWORD},
    )
    r = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    return {"Authorization": f"Bearer {r.json()['data']['access_token']}"}


@pytest.fixture()
def admin(client):
    h = _auth(client, "admin@example.com", "Admin")
    r = client.post("/api/teams", headers=h, json={"name": "Team Alpha"})
    assert r.status_code == 201, r.text
    return h, r.json()["data"]


def _join(client, code, email="member@example.com"):
    h = _auth(client, email, "Member")
    r = client.post("/api/teams/join", headers=h, json={"join_code": code})
    assert r.status_code == 200, r.text
    return h


def test_creator_becomes_team_admin_and_sees_join_code(admin):
    _, team = admin
    assert team["name"] == "Team Alpha" and team["role"] == "admin" and team["join_code"]


def test_member_joins_but_does_not_see_join_code(client, admin):
    _, team = admin
    h = _join(client, team["join_code"])
    me = client.get("/api/team", headers=h).json()["data"]
    assert me["name"] == "Team Alpha" and me["role"] == "member" and me["join_code"] is None


def test_bad_join_code_and_double_membership(client, admin):
    h, team = admin
    other = _auth(client, "x@example.com", "X")
    assert client.post("/api/teams/join", headers=other, json={"join_code": "nope"}).status_code == 404
    assert client.post("/api/teams/join", headers=h, json={"join_code": team["join_code"]}).status_code == 409
    assert client.post("/api/teams", headers=h, json={"name": "Another"}).status_code == 409


def test_duplicate_team_name_conflict(client, admin):
    other = _auth(client, "x@example.com", "X")
    assert client.post("/api/teams", headers=other, json={"name": "Team Alpha"}).status_code == 409


def test_only_team_admin_can_manage_key(client, admin):
    _, team = admin
    member = _join(client, team["join_code"])
    for call in (
        lambda: client.put("/api/team/llm-key", headers=member, json={"api_key": KEY_A}),
        lambda: client.delete("/api/team/llm-key", headers=member),
        lambda: client.post("/api/team/llm-key/test", headers=member),
    ):
        assert call().status_code == 403
    # Members may read the non-secret status.
    assert client.get("/api/team/llm-key", headers=member).status_code == 200


def test_user_without_team_cannot_manage_key(client):
    h = _auth(client, "solo@example.com", "Solo")
    assert client.get("/api/team", headers=h).status_code == 404
    assert client.put("/api/team/llm-key", headers=h, json={"api_key": KEY_A}).status_code == 404


def test_set_key_never_echoed_and_encrypted_at_rest(client, db, admin):
    h, _ = admin
    r = client.put("/api/team/llm-key", headers=h, json={"api_key": KEY_A})
    assert r.status_code == 200
    assert KEY_A not in r.text
    status = client.get("/api/team/llm-key", headers=h)
    body = status.json()["data"]
    assert body["configured"] is True and body["last4"] == "2222"
    assert body["source"] == "team" and body["model"]
    assert KEY_A not in status.text and "ciphertext" not in status.text.lower()
    team = db.scalar(select(Team))
    db.refresh(team)
    assert team.llm_api_key_ciphertext and KEY_A not in team.llm_api_key_ciphertext
    dump = str(db.execute(text("select * from teams")).all())
    assert KEY_A not in dump and "AAAA1111" not in dump


def test_team_endpoint_does_not_leak_key_or_ciphertext(client, admin):
    h, _ = admin
    client.put("/api/team/llm-key", headers=h, json={"api_key": KEY_A})
    assert KEY_A not in client.get("/api/team", headers=h).text
    assert "ciphertext" not in client.get("/api/team", headers=h).text.lower()


def test_teams_keep_separate_keys(client, db, admin):
    h, _ = admin
    h2 = _auth(client, "b@example.com", "B")
    client.post("/api/teams", headers=h2, json={"name": "Team Beta"})
    client.put("/api/team/llm-key", headers=h, json={"api_key": KEY_A})
    client.put("/api/team/llm-key", headers=h2, json={"api_key": KEY_B})
    teams = db.scalars(select(Team).order_by(Team.id)).all()
    assert teams[0].llm_api_key_ciphertext != teams[1].llm_api_key_ciphertext
    assert client.get("/api/team/llm-key", headers=h).json()["data"]["last4"] == "2222"
    assert client.get("/api/team/llm-key", headers=h2).json()["data"]["last4"] == "4444"


def test_delete_key(client, admin):
    h, _ = admin
    client.put("/api/team/llm-key", headers=h, json={"api_key": KEY_A})
    assert client.delete("/api/team/llm-key", headers=h).status_code == 200
    body = client.get("/api/team/llm-key", headers=h).json()["data"]
    assert body["configured"] is False and body["last4"] is None


def test_unconfigured_status(client, admin):
    h, _ = admin
    body = client.get("/api/team/llm-key", headers=h).json()["data"]
    assert body == {**body, "configured": False, "last4": None, "source": "none"}


@pytest.mark.parametrize(
    "payload",
    [
        {"api_key": "short"},
        {"api_key": "has space inside key"},
        {"api_key": "x" * 600},
        {"api_key": KEY_A, "base_url": "https://evil.example/v1"},
        {"api_key": KEY_A, "base_url": "http://api.tokenrouter.com/v1"},
        {"api_key": KEY_A, "base_url": "https://127.0.0.1/v1"},
        {"api_key": KEY_A, "base_url": "https://api.tokenrouter.com.evil.example/v1"},
        {"api_key": KEY_A, "model": "bad model!"},
        {"api_key": KEY_A, "unexpected": 1},
    ],
)
def test_invalid_key_payloads_rejected(client, admin, payload):
    h, _ = admin
    r = client.put("/api/team/llm-key", headers=h, json=payload)
    assert r.status_code == 422
    assert KEY_A not in r.text and "x" * 50 not in r.text


def test_allowed_base_url_and_model_accepted(client, admin):
    h, _ = admin
    r = client.put(
        "/api/team/llm-key",
        headers=h,
        json={"api_key": KEY_A, "base_url": "https://api.tokenrouter.com/v1", "model": "deepseek/other-free"},
    )
    assert r.status_code == 200
    assert client.get("/api/team/llm-key", headers=h).json()["data"]["model"] == "deepseek/other-free"


def test_test_endpoint_reports_result_without_key(client, admin, monkeypatch):
    h, _ = admin
    client.put("/api/team/llm-key", headers=h, json={"api_key": KEY_A})
    seen = {}

    def fake_check(config, **_):
        seen["key"] = config.api_key.get_secret_value()
        return KeyCheckResult(ok=False, category="invalid_key", message="The provider rejected this API key.")

    monkeypatch.setattr(team_module, "check_key", fake_check)
    r = client.post("/api/team/llm-key/test", headers=h)
    assert r.status_code == 200
    assert seen["key"] == KEY_A  # decrypted server-side only
    data = r.json()["data"]
    assert data == {"ok": False, "category": "invalid_key", "message": "The provider rejected this API key."}
    assert KEY_A not in r.text


def test_test_endpoint_without_key_is_clear(client, admin):
    h, _ = admin
    r = client.post("/api/team/llm-key/test", headers=h)
    assert r.status_code == 409 and "api key" in r.json()["error"].lower()


def test_llm_endpoints_require_auth(client):
    for method, path in [
        ("get", "/api/team"),
        ("put", "/api/team/llm-key"),
        ("get", "/api/team/llm-key"),
        ("delete", "/api/team/llm-key"),
        ("post", "/api/team/llm-key/test"),
        ("post", "/api/teams"),
    ]:
        assert getattr(client, method)(path).status_code == 401, path


def test_api_key_never_appears_in_logs(client, admin, caplog):
    import logging

    h, _ = admin
    with caplog.at_level(logging.DEBUG):
        client.put("/api/team/llm-key", headers=h, json={"api_key": KEY_A})
        client.get("/api/team/llm-key", headers=h)
    assert KEY_A not in caplog.text
