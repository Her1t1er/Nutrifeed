from app.core.config import get_settings
from tests.conftest import API, PASSWORD, register


def test_register_returns_tokens_and_no_secrets(client):
    _, body = register(client, "teacher", email="Teacher@Example.org")
    assert body["token_type"] == "bearer" and body["access_token"] and body["refresh_token"]
    user = body["user"]
    assert user["email"] == "teacher@example.org" and user["role"] == "teacher"
    assert "password" not in str(user) and "hash" not in str(user)


def test_register_duplicate_email(client):
    register(client, email="dup@example.org")
    r = client.post(f"{API}/auth/register", json={"full_name": "X Y", "email": "DUP@example.org",
                                                  "password": PASSWORD, "role": "parent"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "EMAIL_TAKEN"


def test_cannot_self_register_as_admin(client):
    r = client.post(f"{API}/auth/register", json={"full_name": "X Y", "email": "a@example.org",
                                                  "password": PASSWORD, "role": "admin"})
    assert r.status_code == 422


def test_weak_password_rejected_without_echoing_it(client):
    r = client.post(f"{API}/auth/register", json={"full_name": "X Y", "email": "w@example.org",
                                                  "password": "12345678", "role": "parent"})
    assert r.status_code == 422
    assert "12345678" not in r.text


def test_login_and_me(client):
    register(client, email="p@example.org")
    r = client.post(f"{API}/auth/login", json={"email": "p@example.org", "password": PASSWORD})
    assert r.status_code == 200
    me = client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert me.status_code == 200 and me.json()["email"] == "p@example.org"


def test_invalid_credentials_are_indistinguishable(client):
    register(client, email="p@example.org")
    wrong_pw = client.post(f"{API}/auth/login", json={"email": "p@example.org", "password": "nope-nope1"})
    no_user = client.post(f"{API}/auth/login", json={"email": "ghost@example.org", "password": "nope-nope1"})
    assert wrong_pw.status_code == no_user.status_code == 401
    assert wrong_pw.json() == no_user.json()
    assert wrong_pw.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_token_validation(client):
    assert client.get(f"{API}/auth/me").status_code == 401
    r = client.get(f"{API}/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "INVALID_TOKEN"


def test_expired_token(client, monkeypatch):
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "-1")
    get_settings.cache_clear()
    headers, _ = register(client)
    r = client.get(f"{API}/auth/me", headers=headers)
    assert r.status_code == 401 and r.json()["error"]["code"] == "TOKEN_EXPIRED"


def test_refresh_rotation_and_reuse_detection(client):
    _, body = register(client)
    old = body["refresh_token"]
    r1 = client.post(f"{API}/auth/refresh", json={"refresh_token": old})
    assert r1.status_code == 200
    new = r1.json()["refresh_token"]
    assert new != old
    # re-using the rotated token is treated as theft: every session is revoked
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": old}).status_code == 401
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": new}).status_code == 401


def test_logout_revokes_refresh_token(client):
    headers, body = register(client)
    r = client.post(f"{API}/auth/logout", json={"refresh_token": body["refresh_token"]}, headers=headers)
    assert r.status_code == 200
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": body["refresh_token"]}).status_code == 401


def test_logout_all_devices_invalidates_access_tokens(client):
    headers, _ = register(client)
    client.post(f"{API}/auth/logout", json={"all_devices": True}, headers=headers)
    assert client.get(f"{API}/auth/me", headers=headers).status_code == 401


def test_password_reset_flow(client, db, monkeypatch):
    from app.services import auth_service
    headers, _ = register(client, email="reset@example.org")
    sent = {}
    monkeypatch.setattr(auth_service, "send_email", lambda to, subject, body: sent.update(to=to, body=body))
    r = client.post(f"{API}/auth/forgot-password", json={"email": "reset@example.org"})
    assert r.status_code == 202
    assert "token" not in r.text  # never returned in the response
    token = sent["body"].split("token=")[1].split()[0]
    # unknown e-mail: same response, nothing sent
    sent.clear()
    r2 = client.post(f"{API}/auth/forgot-password", json={"email": "nobody@example.org"})
    assert r2.status_code == 202 and r2.json() == r.json() and not sent

    assert client.post(f"{API}/auth/reset-password",
                       json={"token": token, "new_password": "N3w-password!"}).status_code == 200
    assert client.get(f"{API}/auth/me", headers=headers).status_code == 401  # old sessions ended
    assert client.post(f"{API}/auth/login", json={"email": "reset@example.org",
                                                  "password": "N3w-password!"}).status_code == 200
    # tokens are single use
    assert client.post(f"{API}/auth/reset-password",
                       json={"token": token, "new_password": "An0ther-pass!"}).status_code == 422


def test_profile_update_and_deactivation(client):
    headers, _ = register(client, email="me@example.org")
    r = client.patch(f"{API}/users/me", json={"preferred_language": "rw"}, headers=headers)
    assert r.json()["preferred_language"] == "rw"
    assert client.post(f"{API}/users/me/deactivate", headers=headers).status_code == 200
    r = client.post(f"{API}/auth/login", json={"email": "me@example.org", "password": PASSWORD})
    assert r.status_code == 401 and r.json()["error"]["code"] == "ACCOUNT_DEACTIVATED"


def test_role_permissions_admin_endpoints(client, parent, admin_headers):
    assert client.get(f"{API}/admin/models", headers=parent).status_code == 403
    assert client.get(f"{API}/admin/dataset/summary", headers=parent).status_code == 403
    assert client.get(f"{API}/admin/models", headers=admin_headers).status_code == 200


def test_admin_cannot_create_children(client, admin_headers):
    r = client.post(f"{API}/children", json={"display_name": "X", "date_of_birth": "2022-01-01"},
                    headers=admin_headers)
    assert r.status_code == 403


def test_rate_limit(client, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_AUTH", "3/60")
    get_settings.cache_clear()
    codes = [client.post(f"{API}/auth/login", json={"email": "x@example.org", "password": "whatever1"}).status_code
             for _ in range(4)]
    assert codes == [401, 401, 401, 429]


def test_security_headers_and_cors(client):
    r = client.get(f"{API}/health", headers={"Origin": "http://localhost:5173"})
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
    r = client.get(f"{API}/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in r.headers
