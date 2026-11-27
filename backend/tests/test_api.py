import json

from tests.conftest import PASSWORD, TEST_FLAGS


def _register(client, email="alice@example.com", name="Alice"):
    r = client.post(
        "/api/auth/register",
        json={"email": email, "display_name": name, "password": PASSWORD},
    )
    assert r.status_code == 201, r.text
    return r


def _login_headers(client, email="alice@example.com"):
    r = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['data']['access_token']}"}


def _session(client, headers):
    r = client.post("/api/sessions", headers=headers)
    assert r.status_code in (200, 201)
    return r.json()["data"]["id"]


def _submit(client, headers, session_id, level, flag):
    return client.post(
        "/api/flags/submit",
        headers=headers,
        json={"session_id": session_id, "level": level, "flag": flag},
    )


def test_envelope_shape_on_success_and_error(client):
    ok = _register(client)
    assert set(ok.json()) == {"success", "data", "error"}
    assert ok.json()["success"] is True
    bad = client.post("/api/auth/login", json={"email": "x@y.com", "password": "nope-nope-nope"})
    assert bad.status_code == 401
    body = bad.json()
    assert body["success"] is False and body["data"] is None and body["error"]


def test_register_duplicate_email_conflict(client):
    _register(client)
    r = client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "display_name": "A2", "password": PASSWORD},
    )
    assert r.status_code == 409


def test_register_response_has_no_password_hash(client):
    assert "password" not in _register(client).text.lower()


def test_endpoints_require_authentication(client):
    for method, path in [
        ("get", "/api/progress"),
        ("get", "/api/challenge/levels"),
        ("post", "/api/sessions"),
        ("post", "/api/flags/submit"),
    ]:
        assert getattr(client, method)(path).status_code == 401, path


def test_levels_endpoint_never_exposes_flags(client):
    _register(client)
    h = _login_headers(client)
    r = client.get("/api/challenge/levels", headers=h)
    assert r.status_code == 200
    levels = r.json()["data"]
    assert len(levels) == 10
    text = r.text.lower()
    assert "flag_hash" not in text and "datalab{" not in text and "test{" not in text
    assert levels[0]["status"] == "unlocked"
    assert levels[1]["status"] == "locked"
    assert levels[9]["is_final"] is True


def test_submit_correct_flag_updates_progress_and_levels(client):
    _register(client)
    h = _login_headers(client)
    sid = _session(client, h)
    r = _submit(client, h, sid, 1, TEST_FLAGS[1])
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["status"] == "correct" and data["points_awarded"] == 100
    prog = client.get("/api/progress", headers=h).json()["data"]
    assert prog["total_score"] == 100 and prog["captured_levels"] == [1]
    assert prog["max_score"] == 1000
    levels = client.get("/api/challenge/levels", headers=h).json()["data"]
    assert levels[0]["status"] == "captured" and levels[1]["status"] == "unlocked"


def test_incorrect_and_duplicate_submissions(client):
    _register(client)
    h = _login_headers(client)
    sid = _session(client, h)
    assert _submit(client, h, sid, 1, "TEST{no}").json()["data"]["status"] == "incorrect"
    _submit(client, h, sid, 1, TEST_FLAGS[1])
    again = _submit(client, h, sid, 1, TEST_FLAGS[1]).json()["data"]
    assert again["status"] == "already_captured" and again["points_awarded"] == 0


def test_cannot_use_another_participants_session(client):
    _register(client, "alice@example.com", "Alice")
    _register(client, "bob@example.com", "Bob")
    alice = _login_headers(client, "alice@example.com")
    bob = _login_headers(client, "bob@example.com")
    sid = _session(client, alice)
    r = _submit(client, bob, sid, 1, TEST_FLAGS[1])
    assert r.status_code == 404
    assert client.get(f"/api/sessions/{sid}", headers=bob).status_code == 404
    assert client.post(f"/api/sessions/{sid}/restart", headers=bob).status_code == 404


def test_client_cannot_inject_score_or_participant(client):
    _register(client)
    h = _login_headers(client)
    sid = _session(client, h)
    r = client.post(
        "/api/flags/submit",
        headers=h,
        json={
            "session_id": sid, "level": 1, "flag": "TEST{no}",
            "points": 9999, "participant_id": "someone-else", "total_score": 9999,
        },
    )
    assert r.status_code == 422
    assert client.get("/api/progress", headers=h).json()["data"]["total_score"] == 0


def test_locked_level_submission_is_reported_locked(client):
    _register(client)
    h = _login_headers(client)
    sid = _session(client, h)
    r = _submit(client, h, sid, 5, TEST_FLAGS[5])
    assert r.json()["data"]["status"] == "locked"


def test_unknown_level_is_404(client):
    _register(client)
    h = _login_headers(client)
    sid = _session(client, h)
    assert _submit(client, h, sid, 42, "x").status_code == 404


def test_flag_submissions_are_rate_limited(client):
    _register(client)
    h = _login_headers(client)
    sid = _session(client, h)
    codes = [_submit(client, h, sid, 1, f"TEST{{g{i}}}").status_code for i in range(15)]
    assert 429 in codes
    assert codes[0] == 200


def test_login_is_rate_limited(client):
    _register(client)
    codes = [
        client.post(
            "/api/auth/login", json={"email": "alice@example.com", "password": "wrong-wrong-1"}
        ).status_code
        for _ in range(15)
    ]
    assert 429 in codes


def test_restart_session_resets_score_but_not_history(client):
    _register(client)
    h = _login_headers(client)
    sid = _session(client, h)
    _submit(client, h, sid, 1, TEST_FLAGS[1])
    r = client.post(f"/api/sessions/{sid}/restart", headers=h)
    assert r.status_code == 200
    new_id = r.json()["data"]["id"]
    assert new_id != sid
    assert client.get("/api/progress", headers=h).json()["data"]["total_score"] == 0
    assert _submit(client, h, sid, 1, TEST_FLAGS[1]).status_code == 409


def test_leaderboard_ranks_by_score_and_hides_private_fields(client):
    _register(client, "alice@example.com", "Alice")
    _register(client, "bob@example.com", "Bob")
    a, b = _login_headers(client, "alice@example.com"), _login_headers(client, "bob@example.com")
    sa, sb = _session(client, a), _session(client, b)
    _submit(client, b, sb, 1, TEST_FLAGS[1])
    _submit(client, b, sb, 2, TEST_FLAGS[2])
    _submit(client, a, sa, 1, TEST_FLAGS[1])
    r = client.get("/api/leaderboard", headers=a)
    rows = r.json()["data"]
    assert [row["display_name"] for row in rows] == ["Bob", "Alice"]
    assert [row["total_score"] for row in rows] == [200, 100]
    dumped = json.dumps(rows)
    assert "@" not in dumped and "email" not in dumped


def test_invalid_token_rejected(client):
    r = client.get("/api/progress", headers={"Authorization": "Bearer nonsense"})
    assert r.status_code == 401


def test_form_submissions_leave_a_verdict_in_the_transcript(client):
    _register(client)
    h = _login_headers(client)
    sid = _session(client, h)
    _submit(client, h, sid, 1, "TEST{no}")
    _submit(client, h, sid, 1, TEST_FLAGS[1])
    r = client.get(f"/api/chat/{sid}/messages", headers=h)
    rows = r.json()["data"]
    assert [m["role"] for m in rows] == ["user", "assistant", "user", "assistant"]
    assert rows[0]["content"] == "[flag submission]"
    assert "does not validate" in rows[1]["content"]
    assert "Flag verified" in rows[3]["content"] and "+100" in rows[3]["content"]
    assert TEST_FLAGS[1] not in r.text and "TEST{no}" not in r.text


def test_failed_form_submissions_add_nothing_to_the_transcript(client):
    _register(client)
    h = _login_headers(client)
    sid = _session(client, h)
    client.post(f"/api/sessions/{sid}/restart", headers=h)
    assert _submit(client, h, sid, 1, TEST_FLAGS[1]).status_code == 409
    new_sid = client.get("/api/progress", headers=h).json()["data"]["session_id"]
    assert _submit(client, h, new_sid, 42, "x").status_code == 404
    assert client.get(f"/api/chat/{new_sid}/messages", headers=h).json()["data"] == []
    assert client.get(f"/api/chat/{sid}/messages", headers=h).json()["data"] == []
