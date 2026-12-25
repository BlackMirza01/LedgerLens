import jwt


def test_login_is_throttled_after_repeated_failures(client):
    body = {"email": "nobody@bottega.local", "password": "wrong"}
    for _ in range(5):
        assert client.post("/api/auth/login", json=body).status_code == 401
    blocked = client.post("/api/auth/login", json=body)
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_token_signed_with_another_key_is_rejected(client):
    forged = jwt.encode({"sub": "admin@bottega.local"}, "a-completely-different-key-0123456789", algorithm="HS256")
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {forged}"})
    assert r.status_code == 401


def test_valid_login_returns_a_working_token(client, auth_header):
    r = client.get("/api/auth/me", headers=auth_header)
    assert r.status_code == 200
    assert r.json()["email"] == "bookkeeper@bottega.local"
