from tests.conftest import PASSWORD


def register(client, email="alice@example.com", name="Alice"):
    return client.post("/api/auth/register", json={"email": email, "display_name": name, "password": PASSWORD})


def test_register_login_and_envelope_shape(client):
    r = register(client)
    assert r.status_code == 201 and set(r.json()) == {"success", "data", "error"}
    assert "password" not in r.text.lower()
    login = client.post("/api/auth/login", json={"email": "alice@example.com", "password": PASSWORD})
    assert login.status_code == 200 and login.json()["data"]["token_type"] == "bearer"


def test_bad_credentials_and_duplicate_email(client):
    register(client)
    bad = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "wrong-wrong-1"})
    assert bad.status_code == 401 and bad.json()["success"] is False and bad.json()["data"] is None
    assert register(client).status_code == 409


def test_register_validates_input(client):
    r = client.post("/api/auth/register", json={"email": "x@y.com", "display_name": "x", "password": "short"})
    assert r.status_code == 422
    r = client.post("/api/auth/register", json={"email": "x@y.com", "display_name": "x", "password": PASSWORD, "role": "admin"})
    assert r.status_code == 422  # unknown fields are rejected


def test_protected_routes_reject_missing_and_invalid_tokens(client):
    assert client.get("/api/play/session").status_code == 401
    assert client.get("/api/play/session", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_login_and_register_are_rate_limited(client):
    register(client)
    codes = [client.post("/api/auth/login", json={"email": "alice@example.com", "password": "wrong-wrong-1"}).status_code for _ in range(15)]
    assert 429 in codes


def test_security_headers_are_set(client):
    r = client.get("/health")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
