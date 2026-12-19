import hashlib
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app import security
from app.config import settings
from app.database import SessionLocal
from app.models import User

from .conftest import REQUESTER, login


def test_health_checks_database(client):
    for path in ("/health", "/api/health"):
        response = client.get(path)
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "database": "ok"}


def test_login_and_me(client):
    headers = login(client, REQUESTER)
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["role"] == "requester"


def test_login_is_case_and_space_insensitive(client):
    response = client.post("/api/auth/login", json={"email": "  Mai.Nguyen@ACME.local ", "password": "demo-password"})
    assert response.status_code == 200


def test_wrong_password_and_unknown_user_look_the_same(client):
    wrong = client.post("/api/auth/login", json={"email": REQUESTER, "password": "nope"})
    unknown = client.post("/api/auth/login", json={"email": "ghost@acme.local", "password": "nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_login_is_rate_limited(client):
    for _ in range(settings.login_rate_limit_per_minute):
        assert client.post("/api/auth/login", json={"email": REQUESTER, "password": "bad"}).status_code == 401
    blocked = client.post("/api/auth/login", json={"email": REQUESTER, "password": "demo-password"})
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_missing_bad_and_expired_tokens_are_401(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer nonsense"}).status_code == 401
    with SessionLocal() as db:
        user = db.execute(select(User).where(User.email == REQUESTER)).scalar_one()
        old = security.create_token(user, now=datetime.now(UTC) - timedelta(days=2))
        good = security.create_token(user)
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {old}"}).status_code == 401
    payload, _signature = good.rsplit(".", 1)
    forged = f"{payload}.{'0' * 64}"
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_password_hashes_are_salted_per_user():
    first, second = security.hash_password("same-password"), security.hash_password("same-password")
    assert first != second
    assert security.verify_password("same-password", first)
    assert not security.verify_password("other-password", first)
    assert not security.verify_password("x", "pbkdf2_sha256$broken")


def test_legacy_hash_still_logs_in_and_is_upgraded(client):
    legacy = hashlib.pbkdf2_hmac("sha256", b"old-password-123", security.LEGACY_SALT, security.LEGACY_ITERATIONS).hex()
    with SessionLocal() as db:
        user = db.execute(select(User).where(User.email == REQUESTER)).scalar_one()
        user.password_hash = legacy
        db.commit()
    login(client, REQUESTER, "old-password-123")
    with SessionLocal() as db:
        stored = db.execute(select(User.password_hash).where(User.email == REQUESTER)).scalar_one()
    assert stored.startswith("pbkdf2_sha256$")


def test_register_creates_requester_who_can_log_in_again(client):
    body = {"name": "  Hoa Le ", "email": "Hoa.Le@Acme.local", "password": "long-enough-pass", "department": "HR"}
    response = client.post("/api/auth/register", json=body)
    assert response.status_code == 201, response.text
    user = response.json()["user"]
    assert user == {**user, "name": "Hoa Le", "email": "hoa.le@acme.local", "role": "requester"}
    login(client, "hoa.le@acme.local", "long-enough-pass")
    duplicate = client.post("/api/auth/register", json=body)
    assert duplicate.status_code == 409


def test_register_rejects_bad_input(client):
    bad_email = {"name": "Hoa", "email": "not-an-email", "password": "long-enough-pass", "department": "HR"}
    assert client.post("/api/auth/register", json=bad_email).status_code == 422
    blank_name = {"name": "   ", "email": "a@b.co", "password": "long-enough-pass", "department": "HR"}
    assert client.post("/api/auth/register", json=blank_name).status_code == 422
    role_escalation = {**bad_email, "email": "x@y.co", "role": "approver"}
    assert client.post("/api/auth/register", json=role_escalation).status_code == 422


def test_register_can_be_disabled(client, monkeypatch):
    from app.routers import auth

    monkeypatch.setattr(auth, "settings", type("S", (), {"allow_registration": False})())
    body = {"name": "Hoa", "email": "hoa@acme.local", "password": "long-enough-pass", "department": "HR"}
    assert client.post("/api/auth/register", json=body).status_code == 403
    assert client.get("/api/auth/config").json() == {"allow_registration": False}
