from datetime import datetime

from .conftest import login, new_request


def seeded(client, headers) -> dict:
    return client.get("/api/requests", headers=headers).json()[-1]


def run_to_approval(client, requester, procurement, **overrides) -> dict:
    item = new_request(client, requester, **overrides)
    checked = client.post(f"/api/requests/{item['id']}/policy-check", headers=procurement)
    assert checked.status_code == 200, checked.text
    assert checked.json()["status"] == "sourcing"
    quotes = client.post(f"/api/requests/{item['id']}/quotes", headers=procurement).json()
    approved = next(q for q in quotes if q["compliance_status"] == "approved")
    selected = client.post(f"/api/requests/{item['id']}/select-quote", json={"quote_id": approved["id"]}, headers=procurement)
    assert selected.status_code == 200, selected.text
    assert selected.json()["status"] == "pending_approval"
    return selected.json()


def test_full_happy_path_creates_a_pr(client, requester, procurement, approver):
    item = run_to_approval(client, requester, procurement)
    assert [q["is_selected"] for q in item["quotes"]].count(True) == 1
    response = client.post(f"/api/requests/{item['id']}/approve", json={"comment": "Đồng ý"}, headers=approver)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "pr_created"
    assert body["pr_number"].startswith("PR-")
    events = [e["event_type"] for e in client.get(f"/api/requests/{item['id']}/audit", headers=requester).json()]
    assert events == ["approved", "quote_selected", "rfq_completed", "policy_passed", "created"]


def test_timestamps_carry_a_utc_offset(client, requester):
    item = new_request(client, requester)
    for value in (item["created_at"], item["updated_at"]):
        assert datetime.fromisoformat(value).utcoffset() is not None
    event = client.get(f"/api/requests/{item['id']}/audit", headers=requester).json()[0]
    assert datetime.fromisoformat(event["created_at"]).utcoffset() is not None


def test_policy_check_cannot_reopen_a_finished_request(client, requester, procurement, approver):
    item = run_to_approval(client, requester, procurement)
    client.post(f"/api/requests/{item['id']}/approve", json={"comment": "Đồng ý"}, headers=approver)
    again = client.post(f"/api/requests/{item['id']}/policy-check", headers=procurement)
    assert again.status_code == 409
    assert client.get(f"/api/requests/{item['id']}", headers=procurement).json()["status"] == "pr_created"


def test_unapproved_category_needs_info(client, requester, procurement):
    item = new_request(client, requester, category="furniture")
    body = client.post(f"/api/requests/{item['id']}/policy-check", headers=procurement).json()
    assert body["status"] == "needs_info"
    assert "category" in body["policy_result"]


def test_unknown_cost_center_has_no_budget(client, requester, procurement):
    item = new_request(client, requester, cost_center="marketing")
    assert item["cost_center"] == "MARKETING"
    body = client.post(f"/api/requests/{item['id']}/policy-check", headers=procurement).json()
    assert body["status"] == "needs_info"
    assert body["budget_available"] == 0


def test_budget_held_by_other_requests_counts(client, requester, procurement):
    # PRODUCT has 420M; the seeded request (190M, in sourcing) already holds part of it.
    item = new_request(client, requester, estimated_amount=250_000_000)
    body = client.post(f"/api/requests/{item['id']}/policy-check", headers=procurement).json()
    assert body["status"] == "needs_info"
    assert body["budget_available"] == 230_000_000


def test_requester_can_fix_and_resubmit(client, requester, procurement):
    item = new_request(client, requester, estimated_amount=250_000_000)
    client.post(f"/api/requests/{item['id']}/policy-check", headers=procurement)
    update = {
        "title": "Laptop cho team Product (giảm số lượng)",
        "category": "laptop",
        "quantity": 3,
        "estimated_amount": 90_000_000,
        "cost_center": "PRODUCT",
        "business_justification": "Giảm số lượng để vừa ngân sách còn lại.",
    }
    response = client.put(f"/api/requests/{item['id']}", json=update, headers=requester)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "policy_review"
    assert response.json()["policy_result"] is None
    checked = client.post(f"/api/requests/{item['id']}/policy-check", headers=procurement).json()
    assert checked["status"] == "sourcing"
    # A request that is not waiting for more information cannot be edited.
    assert client.put(f"/api/requests/{item['id']}", json=update, headers=requester).status_code == 409


def test_other_requesters_cannot_see_or_edit(client, requester):
    item = new_request(client, requester)
    client.post(
        "/api/auth/register",
        json={"name": "Hoa Le", "email": "hoa@acme.local", "password": "long-enough-pass", "department": "HR"},
    )
    other = login(client, "hoa@acme.local", "long-enough-pass")
    assert client.get(f"/api/requests/{item['id']}", headers=other).status_code == 404
    assert client.get(f"/api/requests/{item['id']}/audit", headers=other).status_code == 404
    assert client.get("/api/requests", headers=other).json() == []
    assert client.get("/api/dashboard", headers=other).json()["recent_requests"] == []


def test_roles_are_enforced(client, requester, procurement, approver):
    item = new_request(client, requester)
    assert client.post(f"/api/requests/{item['id']}/policy-check", headers=requester).status_code == 403
    assert client.post(f"/api/requests/{item['id']}/approve", json={"comment": "OK!"}, headers=procurement).status_code == 403
    assert client.post("/api/requests", json={}, headers=approver).status_code in (403, 422)
    body = {
        "title": "Monitor",
        "category": "monitor",
        "quantity": 1,
        "estimated_amount": 5_000_000,
        "cost_center": "HR",
        "business_justification": "Màn hình cho nhân sự mới.",
    }
    assert client.post("/api/requests", json=body, headers=approver).status_code == 403


def test_quotes_need_policy_pass_and_are_not_duplicated(client, requester, procurement):
    item = new_request(client, requester)
    assert client.post(f"/api/requests/{item['id']}/quotes", headers=procurement).status_code == 409
    client.post(f"/api/requests/{item['id']}/policy-check", headers=procurement)
    first = client.post(f"/api/requests/{item['id']}/quotes", headers=procurement).json()
    second = client.post(f"/api/requests/{item['id']}/quotes", headers=procurement).json()
    assert len(first) == 3
    assert [q["id"] for q in first] == [q["id"] for q in second]


def test_vendor_needing_compliance_review_cannot_be_selected(client, requester, procurement):
    item = new_request(client, requester)
    client.post(f"/api/requests/{item['id']}/policy-check", headers=procurement)
    quotes = client.post(f"/api/requests/{item['id']}/quotes", headers=procurement).json()
    risky = next(q for q in quotes if q["compliance_status"] != "approved")
    response = client.post(f"/api/requests/{item['id']}/select-quote", json={"quote_id": risky["id"]}, headers=procurement)
    assert response.status_code == 409
    assert (
        client.post(f"/api/requests/{item['id']}/select-quote", json={"quote_id": 99999}, headers=procurement).status_code == 404
    )


def test_quote_over_remaining_budget_cannot_be_selected(client, requester, procurement):
    # The seeded request holds 190M and this one 200M, leaving 30M of PRODUCT's 420M.
    big = new_request(client, requester, estimated_amount=200_000_000)
    assert client.post(f"/api/requests/{big['id']}/policy-check", headers=procurement).json()["status"] == "sourcing"
    small = new_request(client, requester, quantity=12, estimated_amount=30_000_000)
    assert client.post(f"/api/requests/{small['id']}/policy-check", headers=procurement).json()["status"] == "sourcing"
    quotes = client.post(f"/api/requests/{small['id']}/quotes", headers=procurement).json()
    nexa = next(q for q in quotes if q["vendor_name"] == "Nexa Office")
    response = client.post(f"/api/requests/{small['id']}/select-quote", json={"quote_id": nexa["id"]}, headers=procurement)
    assert response.status_code == 409
    assert "budget" in response.json()["detail"]


def test_second_decision_is_refused(client, requester, procurement, approver):
    item = run_to_approval(client, requester, procurement)
    first = client.post(f"/api/requests/{item['id']}/reject", json={"comment": "Chưa cần"}, headers=approver)
    assert first.status_code == 200
    assert first.json()["status"] == "rejected"
    second = client.post(f"/api/requests/{item['id']}/approve", json={"comment": "Đổi ý"}, headers=approver)
    assert second.status_code == 409
    assert client.get(f"/api/requests/{item['id']}", headers=approver).json()["pr_number"] is None


def test_rejected_request_frees_its_budget(client, requester, procurement, approver):
    item = run_to_approval(client, requester, procurement, estimated_amount=200_000_000)
    client.post(f"/api/requests/{item['id']}/reject", json={"comment": "Không cần"}, headers=approver)
    again = new_request(client, requester, estimated_amount=200_000_000)
    assert client.post(f"/api/requests/{again['id']}/policy-check", headers=procurement).json()["status"] == "sourcing"


def test_input_validation(client, requester):
    base = {
        "title": "Laptop",
        "category": "laptop",
        "quantity": 1,
        "estimated_amount": 1_000_000,
        "cost_center": "PRODUCT",
        "business_justification": "Đủ dài để hợp lệ.",
    }
    for change in (
        {"title": "     "},
        {"quantity": 0},
        {"estimated_amount": 0},
        {"estimated_amount": 10**15},
        {"business_justification": "x" * 4001},
        {"status": "pr_created"},
    ):
        response = client.post("/api/requests", json={**base, **change}, headers=requester)
        assert response.status_code == 422, change


def test_list_filters_and_counts(client, requester, procurement):
    for _ in range(3):
        new_request(client, requester)
    response = client.get("/api/requests?limit=2", headers=procurement)
    assert response.headers["X-Total-Count"] == "4"
    assert len(response.json()) == 2
    pending = client.get("/api/requests?status=policy_review", headers=procurement)
    assert pending.headers["X-Total-Count"] == "3"
    assert {r["status"] for r in pending.json()} == {"policy_review"}


def test_dashboard_counts(client, requester, procurement, approver):
    item = run_to_approval(client, requester, procurement)
    client.post(f"/api/requests/{item['id']}/approve", json={"comment": "Đồng ý"}, headers=approver)
    blocked = new_request(client, requester, category="furniture")
    client.post(f"/api/requests/{blocked['id']}/policy-check", headers=procurement)
    body = client.get("/api/dashboard", headers=procurement).json()
    assert body["total_open"] == 2  # seeded request (sourcing) + the blocked one
    assert body["pending_approval"] == 0
    assert body["pr_created_this_month"] == 1
    assert body["policy_exception_rate"] == round(1 / 3 * 100, 1)
    assert len(body["recent_requests"]) == 3
    assert seeded(client, procurement)["title"] == "Laptop onboarding - Product"
