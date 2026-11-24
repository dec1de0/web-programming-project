import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4
import jwt
import pytest
from sqlalchemy import select
from app.database import make_engine, session_factory
from app.models import User, Project
from app.security import password_hasher, ISSUER, AUDIENCE


def register_login(c, name):
    credentials = {"username": name, "password": "correct-password-123"}
    result = c.post("/auth/register", json=credentials)
    assert result.status_code == 201, result.text
    login = c.post("/auth/login", json=credentials)
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"
    assert login.json()["expires_in"] == 1800
    return result.json(), {"Authorization": "Bearer " + login.json()["access_token"]}


def test_register_login_hash_and_errors(anonymous_client, db_url):
    c = anonymous_client
    user, headers = register_login(c, "Alice")
    assert user["username"] == "alice"
    assert "password" not in str(user)
    assert c.get("/api/v1/projects", headers=headers).status_code == 200
    assert (
        c.post(
            "/auth/register",
            json={"username": " ALICE ", "password": "correct-password-123"},
        ).status_code
        == 409
    )
    for name, password in [("alice", "wrong-password"), ("missing", "wrong-password")]:
        r = c.post("/auth/login", json={"username": name, "password": password})
        assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer"
    engine = make_engine(db_url)
    with session_factory(engine)() as s:
        stored = s.scalar(select(User))
        assert stored.password_hash.startswith("$argon2id$")
        assert password_hasher.verify("correct-password-123", stored.password_hash)
        assert stored.password_hash != "correct-password-123"
    engine.dispose()


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"username": "ab", "password": "valid-password"},
        {"username": "bad space", "password": "valid-password"},
        {"username": "alice", "password": "short"},
        {"username": "alice", "password": "x" * 129},
        {"username": "alice", "password": "valid-password", "role": "admin"},
    ],
)
def test_invalid_registration_does_not_echo_password(anonymous_client, body):
    r = anonymous_client.post("/auth/register", json=body)
    assert r.status_code == 422
    assert all("input" not in e for e in r.json()["detail"])


def test_password_whitespace_and_salted_hashes(anonymous_client, db_url):
    c = anonymous_client
    for name in ["alice", "bob"]:
        assert (
            c.post(
                "/auth/register", json={"username": name, "password": "  passphrase  "}
            ).status_code
            == 201
        )
    assert (
        c.post(
            "/auth/login", json={"username": "alice", "password": "passphrase"}
        ).status_code
        == 401
    )
    assert (
        c.post(
            "/auth/login", json={"username": "alice", "password": "  passphrase  "}
        ).status_code
        == 200
    )
    engine = make_engine(db_url)
    with session_factory(engine)() as s:
        hashes = list(s.scalars(select(User.password_hash)))
        assert len(set(hashes)) == 2
    engine.dispose()


def protected_requests(pid, aid, fid):
    return [
        ("GET", "/api/v1/projects", None),
        ("POST", "/api/v1/projects", {"name": "new"}),
        ("GET", f"/api/v1/projects/{pid}", None),
        ("PATCH", f"/api/v1/projects/{pid}", {"description": "hacked"}),
        ("DELETE", f"/api/v1/projects/{pid}", None),
        ("GET", f"/api/v1/projects/{pid}/audits", None),
        ("POST", f"/api/v1/projects/{pid}/audits", {"kind": "code", "source": "x=1"}),
        ("GET", f"/api/v1/audits/{aid}", None),
        ("GET", f"/api/v1/audits/{aid}/report", None),
        ("GET", f"/api/v1/audits/{aid}/findings", None),
        (
            "PATCH",
            f"/api/v1/audits/{aid}/findings/{fid}",
            {"status": "resolved", "resolution_note": "hacked"},
        ),
    ]


def test_all_endpoints_require_bearer(anonymous_client):
    c = anonymous_client
    for method, path, body in protected_requests(uuid4(), uuid4(), uuid4()):
        r = c.request(method, path, json=body)
        assert r.status_code == 401, (method, path, r.text)
    for value in ["Bearer invalid", "Basic abc", "Bearer"]:
        assert (
            c.get("/api/v1/projects", headers={"Authorization": value}).status_code
            == 401
        )


def test_other_user_cannot_access_any_resource(anonymous_client):
    c = anonymous_client
    alice, ah = register_login(c, "alice")
    bob, bh = register_login(c, "bob")
    p = c.post("/api/v1/projects", headers=ah, json={"name": "Alice project"}).json()
    a = c.post(
        f'/api/v1/projects/{p["id"]}/audits',
        headers=ah,
        json={"kind": "code", "source": 'eval("x")'},
    ).json()
    findings = c.get(f'/api/v1/audits/{a["id"]}/findings', headers=ah).json()["items"]
    assert c.get("/api/v1/projects", headers=bh).json()["total"] == 0
    assert (
        c.post(
            "/api/v1/projects",
            headers=bh,
            json={"name": "Spoofed", "owner_id": alice["id"]},
        ).status_code
        == 422
    )
    for method, path, body in protected_requests(p["id"], a["id"], findings[0]["id"])[
        2:
    ]:
        r = c.request(method, path, headers=bh, json=body)
        assert r.status_code == 404, (method, path, r.text)
    assert c.get(f'/api/v1/projects/{p["id"]}', headers=ah).json()["description"] == ""
    assert (
        c.get(f'/api/v1/audits/{a["id"]}/report', headers=ah).json()["open_count"] == 1
    )
    assert c.delete(f'/api/v1/projects/{p["id"]}', headers=ah).status_code == 204


@pytest.mark.parametrize(
    "mode",
    [
        "expired",
        "wrong_key",
        "missing_exp",
        "bad_sub",
        "unknown_user",
        "wrong_alg",
        "wrong_issuer",
        "wrong_audience",
        "wrong_type",
    ],
)
def test_invalid_tokens(anonymous_client, mode):
    c = anonymous_client
    user, _ = register_login(c, "alice")
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user["id"],
        "iat": now,
        "exp": now + timedelta(minutes=30),
        "iss": ISSUER,
        "aud": AUDIENCE,
        "type": "access",
    }
    key = os.environ["JWT_SECRET_KEY"]
    algorithm = "HS256"
    if mode == "expired":
        payload["exp"] = now - timedelta(minutes=1)
    elif mode == "wrong_key":
        key = "different-key-not-the-real-secret-12345"
    elif mode == "missing_exp":
        del payload["exp"]
    elif mode == "bad_sub":
        payload["sub"] = "not-a-uuid"
    elif mode == "unknown_user":
        payload["sub"] = str(uuid4())
    elif mode == "wrong_alg":
        algorithm = "HS384"
    elif mode == "wrong_issuer":
        payload["iss"] = "other"
    elif mode == "wrong_audience":
        payload["aud"] = "other-api"
    elif mode == "wrong_type":
        payload["type"] = "refresh"
    token = jwt.encode(payload, key, algorithm=algorithm)
    r = c.get("/api/v1/projects", headers={"Authorization": "Bearer " + token})
    assert r.status_code == 401


def test_legacy_projects_not_claimed(anonymous_client, db_url):
    c = anonymous_client
    engine = make_engine(db_url)
    with session_factory(engine).begin() as s:
        p = Project(name="Legacy", name_key="legacy")
        s.add(p)
        s.flush()
        pid = p.id
    _, headers = register_login(c, "first_user")
    assert c.get("/api/v1/projects", headers=headers).json()["total"] == 0
    assert c.get(f"/api/v1/projects/{pid}", headers=headers).status_code == 404
    engine.dispose()


def test_concurrent_registration(anonymous_client):
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda _: anonymous_client.post(
            "/auth/register", json={"username": "race_user", "password": "correct-password-123"}
        ).status_code, range(3)))
    assert sorted(results) == [201, 409, 409]
    assert anonymous_client.post("/auth/login", json={
        "username": "race_user", "password": "correct-password-123"
    }).status_code == 200
