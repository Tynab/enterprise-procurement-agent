"""Regression tests for the findings of the December 2026 review."""

import dataclasses
import io
import threading
import time
from types import SimpleNamespace

import pytest

from app import agent, manage, services
from app.config import settings
from app.database import SessionLocal
from app.models import PurchaseRequest, RequestStatus, Role, User

from .conftest import APPROVER, PROCUREMENT, REQUESTER, login, new_request
from .test_workflow import run_to_approval


def test_concurrent_policy_checks_cannot_overspend(client, requester, procurement, monkeypatch):
    # HR has 180M. Two 150M requests checked at the same moment must not both pass.
    first = new_request(client, requester, cost_center="HR", estimated_amount=150_000_000)
    second = new_request(client, requester, cost_center="HR", estimated_amount=150_000_000)
    real = services.committed_amount

    def slow(db, cost_center, exclude_id=None):
        value = real(db, cost_center, exclude_id)
        time.sleep(0.3)  # widen the window between reading the budget and writing the decision
        return value

    monkeypatch.setattr(services, "committed_amount", slow)
    with SessionLocal() as db:
        actor = db.query(User).filter_by(email=PROCUREMENT).one()
        actor_id = actor.id

    def check(request_id):
        with SessionLocal() as db:
            services.run_policy_check(db, db.get(PurchaseRequest, request_id), db.get(User, actor_id))
            db.commit()

    threads = [threading.Thread(target=check, args=(item["id"],)) for item in (first, second)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    with SessionLocal() as db:
        statuses = sorted(db.get(PurchaseRequest, item["id"]).status for item in (first, second))
    assert statuses == sorted([RequestStatus.SOURCING, RequestStatus.NEEDS_INFO])


def test_amounts_are_exact_and_limited_to_two_decimals(client, requester):
    item = new_request(client, requester, estimated_amount=1234567.89)
    assert item["estimated_amount"] == 1234567.89
    bad = {**{k: item[k] for k in ("title", "category", "quantity", "cost_center", "business_justification")}}
    response = client.post("/api/requests", json={**bad, "estimated_amount": 10.123}, headers=requester)
    assert response.status_code == 422


def test_dashboard_counts_prs_by_decision_time(client, requester, procurement, approver):
    item = run_to_approval(client, requester, procurement)
    client.post(f"/api/requests/{item['id']}/approve", json={"comment": "Đồng ý"}, headers=approver)
    with SessionLocal() as db:
        stored = db.get(PurchaseRequest, item["id"])
        assert stored.decided_at is not None
        # A later edit to updated_at (an old PR touched this month) must not count it again.
        stored.decided_at = stored.decided_at.replace(year=stored.decided_at.year - 1)
        db.commit()
    assert client.get("/api/dashboard", headers=procurement).json()["pr_created_this_month"] == 0


def test_pr_number_collision_draws_a_new_number(client, requester, procurement, approver, monkeypatch):
    first = run_to_approval(client, requester, procurement, estimated_amount=50_000_000)
    second = run_to_approval(client, requester, procurement, estimated_amount=50_000_000)
    values = iter(["aaaaaaaa", "aaaaaaaa", "bbbbbbbb"])
    monkeypatch.setattr(services, "uuid4", lambda: SimpleNamespace(hex=next(values)))
    one = client.post(f"/api/requests/{first['id']}/approve", json={"comment": "Đồng ý"}, headers=approver).json()
    two = client.post(f"/api/requests/{second['id']}/approve", json={"comment": "Đồng ý"}, headers=approver)
    assert two.status_code == 200, two.text
    assert one["pr_number"].endswith("AAAAAAAA")
    assert two.json()["pr_number"].endswith("BBBBBBBB")


def test_change_password_signs_out_other_sessions(client, requester):
    old_headers = requester
    response = client.post(
        "/api/auth/change-password",
        json={"current_password": "demo-password", "new_password": "a-brand-new-password"},
        headers=old_headers,
    )
    assert response.status_code == 200, response.text
    assert client.get("/api/auth/me", headers=old_headers).status_code == 401
    new_headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=new_headers).status_code == 200
    login(client, REQUESTER, "a-brand-new-password")
    wrong = client.post(
        "/api/auth/change-password",
        json={"current_password": "nope", "new_password": "another-new-password"},
        headers=new_headers,
    )
    assert wrong.status_code == 400


def run_manage(monkeypatch, capsys, *argv, stdin=""):
    monkeypatch.setattr("sys.stdin", io.StringIO(stdin))
    code = manage.main(list(argv))
    out = capsys.readouterr()
    return code, out.out + out.err


def test_management_cli_bootstraps_accounts_and_budgets(client, monkeypatch, capsys):
    code, out = run_manage(
        monkeypatch, capsys,
        "create-user", "--email", "Thu@Acme.vn", "--name", "Thu Vo", "--role", "approver", "--department", "Finance",
        "--password-stdin", stdin="approver-password\n",
    )  # fmt: skip
    assert code == 0, out
    headers = login(client, "thu@acme.vn", "approver-password")
    assert client.get("/api/auth/me", headers=headers).json()["role"] == "approver"

    assert run_manage(monkeypatch, capsys, "create-user", "--email", "thu@acme.vn", "--name", "X", "--role", "approver",
                      "--department", "F", "--password-stdin", stdin="approver-password\n")[0] == 1  # fmt: skip
    assert run_manage(monkeypatch, capsys, "create-user", "--email", "short@acme.vn", "--name", "X", "--role", "approver",
                      "--department", "F", "--password-stdin", stdin="short\n")[0] == 1  # fmt: skip

    # A role change and a disable both end existing sessions.
    assert run_manage(monkeypatch, capsys, "set-role", "--email", "thu@acme.vn", "--role", "procurement")[0] == 0
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    headers = login(client, "thu@acme.vn", "approver-password")
    assert run_manage(monkeypatch, capsys, "disable-user", "--email", "thu@acme.vn")[0] == 0
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    blocked = client.post("/api/auth/login", json={"email": "thu@acme.vn", "password": "approver-password"})
    assert blocked.status_code == 403
    assert run_manage(monkeypatch, capsys, "enable-user", "--email", "thu@acme.vn")[0] == 0
    assert run_manage(monkeypatch, capsys, "reset-password", "--email", "thu@acme.vn", "--password-stdin",
                      stdin="reset-password-123\n")[0] == 0  # fmt: skip
    login(client, "thu@acme.vn", "reset-password-123")

    code, out = run_manage(
        monkeypatch, capsys, "set-budget", "--code", "marketing", "--budget", "50000000", "--name", "Marketing"
    )
    assert code == 0, out
    assert "MARKETING" in run_manage(monkeypatch, capsys, "list-budgets")[1]
    assert "thu@acme.vn" in run_manage(monkeypatch, capsys, "list-users")[1]
    assert run_manage(monkeypatch, capsys, "set-budget", "--code", "X", "--budget", "abc")[0] == 1
    assert run_manage(monkeypatch, capsys, "set-role", "--email", "ghost@acme.vn", "--role", "approver")[0] == 1


def test_new_cost_center_budget_is_used(client, requester, procurement, monkeypatch, capsys):
    run_manage(monkeypatch, capsys, "set-budget", "--code", "MARKETING", "--budget", "50000000")
    item = new_request(client, requester, cost_center="marketing", estimated_amount=40_000_000)
    assert client.post(f"/api/requests/{item['id']}/policy-check", headers=procurement).json()["status"] == "sourcing"


def test_registration_can_be_limited_to_company_domains(client, monkeypatch):
    from app.routers import auth

    monkeypatch.setattr(auth, "settings", dataclasses.replace(settings, registration_email_domains=["acme.vn"]))
    body = {"name": "Hoa Le", "email": "hoa@gmail.com", "password": "long-enough-pass", "department": "HR"}
    assert client.post("/api/auth/register", json=body).status_code == 403
    assert client.post("/api/auth/register", json={**body, "email": "hoa@acme.vn"}).status_code == 201


def test_login_limit_is_per_account_and_client():
    from app import limits

    for _ in range(settings.login_rate_limit_per_minute):
        limits.login_by_account.hit("victim@acme.vn|10.0.0.1")
    with pytest.raises(Exception):  # noqa: B017 - HTTPException 429
        limits.login_by_account.hit("victim@acme.vn|10.0.0.1")
    # The real owner signing in from their own machine is not locked out.
    limits.login_by_account.hit("victim@acme.vn|10.0.0.2")


@pytest.fixture
def agent_on(monkeypatch):
    monkeypatch.setattr(agent, "settings", dataclasses.replace(settings, openai_api_key="sk-test", agent_total_timeout_seconds=0))


def test_agent_has_an_overall_deadline(client, requester, agent_on, monkeypatch):
    monkeypatch.setattr(agent, "make_client", lambda: SimpleNamespace(responses=None))
    item = new_request(client, requester)
    response = client.post(f"/api/requests/{item['id']}/agent", json={"message": "Tóm tắt giúp tôi"}, headers=requester)
    assert response.status_code == 504


def test_agent_refuses_when_all_slots_are_busy(client, requester, agent_on, monkeypatch):
    monkeypatch.setattr(agent, "_slots", threading.BoundedSemaphore(1))
    agent._slots.acquire()
    item = new_request(client, requester)
    response = client.post(f"/api/requests/{item['id']}/agent", json={"message": "Tóm tắt giúp tôi"}, headers=requester)
    assert response.status_code == 503
    assert "busy" in response.json()["detail"]


def test_agent_has_an_organisation_wide_daily_cap(client, requester, procurement, agent_on, monkeypatch):
    from app import limits
    from app.ratelimit import RateLimiter

    monkeypatch.setattr(limits, "agent_global_per_day", RateLimiter(1, 86_400, "daily cap"))
    monkeypatch.setattr(agent, "make_client", lambda: SimpleNamespace(responses=None))
    item = new_request(client, requester)
    client.post(f"/api/requests/{item['id']}/agent", json={"message": "Câu hỏi một"}, headers=requester)
    second = client.post(f"/api/requests/{item['id']}/agent", json={"message": "Câu hỏi hai"}, headers=procurement)
    assert second.status_code == 429
    assert second.json()["detail"] == "daily cap"


def test_roles_from_database_are_plain_text():
    with SessionLocal() as db:
        assert db.query(User).filter_by(email=APPROVER).one().role is Role.APPROVER
