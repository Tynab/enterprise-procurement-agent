"""Demo data for local development. Never runs in production (see config.validate_settings)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import CostCenter, PurchaseRequest, RequestStatus, Role, User
from .security import hash_password
from .services import audit, reference, run_policy_check

DEMO_PASSWORD = "demo-password"
DEMO_USERS = [
    ("Mai Nguyen", "mai.nguyen@acme.local", Role.REQUESTER, "Product"),
    ("Minh Tran", "minh.tran@acme.local", Role.PROCUREMENT, "Procurement"),
    ("Lan Pham", "lan.pham@acme.local", Role.APPROVER, "Finance"),
]
DEMO_BUDGETS = [("PRODUCT", "Product", 420_000_000), ("ENGINEERING", "Engineering", 650_000_000), ("HR", "HR", 180_000_000)]


def seed(db: Session) -> bool:
    """Create the demo accounts and one request. Returns False when data already exists."""
    if db.execute(select(User.id)).first():
        return False
    users = [
        User(name=name, email=email, password_hash=hash_password(DEMO_PASSWORD), role=role, department=department)
        for name, email, role, department in DEMO_USERS
    ]
    db.add_all(users)
    for code, name, budget in DEMO_BUDGETS:
        if db.get(CostCenter, code) is None:
            db.add(CostCenter(code=code, name=name, annual_budget=budget))
    db.flush()
    requester, procurement, _approver = users
    item = PurchaseRequest(
        reference=reference(),
        title="Laptop onboarding - Product",
        category="laptop",
        quantity=8,
        estimated_amount=190_000_000,
        cost_center="PRODUCT",
        business_justification="Trang bị thiết bị cho nhân sự Product mới.",
        status=RequestStatus.POLICY_REVIEW,
        requester_id=requester.id,
    )
    db.add(item)
    db.flush()
    audit(db, item, requester, "created", "Purchase request created by requester.")
    run_policy_check(db, item, procurement)
    db.commit()
    return True
