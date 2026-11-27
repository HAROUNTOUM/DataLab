import pytest
from langchain_core.messages import AIMessage

from app.api import chat as chat_module
from app.api.deps import get_db
from tests.conftest import PASSWORD, TEST_FLAGS
from tests.test_chat_flow import FakeLLM, ProviderError

KEY = "tr_live_AAAA1111BBBB2222"


def _auth(client, email="alice@example.com", name="Alice"):
    client.post("/api/auth/register", json={"email": email, "display_name": name, "password": PASSWORD})
    r = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    return {"Authorization": f"Bearer {r.json()['data']['access_token']}"}


def _session(client, h):
    return client.post("/api/sessions", headers=h).json()["data"]["id"]


def _chat(client, h, sid, message):
    return client.post("/api/chat", headers=h, json={"session_id": sid, "message": message})


@pytest.fixture()
def player(client):
    h = _auth(client)
    return h, _session(client, h)


@pytest.fixture()
def fake(client, monkeypatch):
    llm = FakeLLM()
    monkeypatch.setattr(chat_module, "make_llm_provider", lambda team, settings: (lambda: llm))
    return llm


def test_requires_authentication(client):
    assert client.post("/api/chat", json={"session_id": "x", "message": "hi"}).status_code == 401
    assert client.get("/api/chat/x/messages").status_code == 401


def test_question_flow_returns_envelope(client, player, fake):
    h, sid = player
    r = _chat(client, h, sid, "What is target leakage?")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["success"] and body["data"]["kind"] == "nexus"
    assert body["data"]["reply"] == fake.reply and body["data"]["flag_result"] is None


def test_flag_via_chat_updates_score_and_returns_structured_result(client, player, fake):
    h, sid = player
    r = _chat(client, h, sid, TEST_FLAGS[1])
    data = r.json()["data"]
    assert data["kind"] == "flag" and data["flag_result"]["status"] == "correct"
    assert data["flag_result"]["points_awarded"] == 100 and data["flag_result"]["total_score"] == 100
    assert client.get("/api/progress", headers=h).json()["data"]["total_score"] == 100
    assert fake.calls == []


def test_flags_in_chat_share_the_submission_rate_limit(client, player, fake):
    h, sid = player
    codes = [_chat(client, h, sid, f"TEST{{guess{i}}}").status_code for i in range(15)]
    assert codes[0] == 200 and 429 in codes


def test_chat_is_rate_limited(client, player, fake):
    h, sid = player
    codes = [_chat(client, h, sid, "hint").status_code for _ in range(40)]
    assert 429 in codes


def test_other_participants_session_is_404(client, player, fake):
    _, sid = player
    bob = _auth(client, "bob@example.com", "Bob")
    assert _chat(client, bob, sid, "hint").status_code == 404
    assert client.get(f"/api/chat/{sid}/messages", headers=bob).status_code == 404


def test_restarted_session_is_409(client, player, fake):
    h, sid = player
    client.post(f"/api/sessions/{sid}/restart", headers=h)
    assert _chat(client, h, sid, "hint").status_code == 409


def test_request_validation(client, player, fake):
    h, sid = player
    assert _chat(client, h, sid, "").status_code == 422
    assert _chat(client, h, sid, "x" * 2001).status_code == 422
    r = client.post("/api/chat", headers=h, json={"session_id": sid, "message": "hi", "participant_id": "z"})
    assert r.status_code == 422


def test_missing_team_key_gives_clear_409_but_hints_still_work(client, player):
    h, sid = player
    r = _chat(client, h, sid, "What is leakage?")
    assert r.status_code == 409 and "api key" in r.json()["error"].lower()
    assert _chat(client, h, sid, "hint").status_code == 200


@pytest.mark.parametrize(
    ("status", "http"), [(401, 409), (402, 409), (429, 429), (500, 503)]
)
def test_provider_failures_map_to_http_codes_without_details(client, player, monkeypatch, status, http):
    h, sid = player
    llm = FakeLLM()
    llm.error = ProviderError(status)
    monkeypatch.setattr(chat_module, "make_llm_provider", lambda team, settings: (lambda: llm))
    r = _chat(client, h, sid, "What is leakage?")
    assert r.status_code == http
    assert "secret details" not in r.text and r.json()["error"]


def test_real_team_key_flow_uses_the_team_key(client, player, monkeypatch):
    h, sid = player
    assert client.post("/api/teams", headers=h, json={"name": "Alpha"}).status_code == 201
    assert client.put("/api/team/llm-key", headers=h, json={"api_key": KEY}).status_code == 200
    seen = {}

    class Capture(FakeLLM):
        pass

    def fake_build(config):
        seen["key"] = config.api_key.get_secret_value()
        seen["model"] = config.model
        return Capture()

    monkeypatch.setattr(chat_module, "build_chat_model", fake_build)
    r = _chat(client, h, sid, "What is leakage?")
    assert r.status_code == 200 and seen["key"] == KEY
    assert seen["model"] == "deepseek/deepseek-v4.1-flash-1017-free"
    assert KEY not in r.text


def test_history_endpoint_returns_ordered_messages_without_flag_text(client, player, fake):
    h, sid = player
    _chat(client, h, sid, "Lab_Room seems to reveal the target.")
    _chat(client, h, sid, f"answer: {TEST_FLAGS[1]}")
    r = client.get(f"/api/chat/{sid}/messages", headers=h)
    rows = r.json()["data"]
    assert [m["role"] for m in rows][:2] == ["user", "assistant"]
    assert TEST_FLAGS[1] not in r.text
    assert any(m["content"] == "[flag submission]" for m in rows)
