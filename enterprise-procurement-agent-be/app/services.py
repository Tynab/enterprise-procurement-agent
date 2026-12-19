from decimal import Decimal
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from .config import POLICY_VERSION
from .database import utcnow
from .models import AuditEvent, CostCenter, PurchaseRequest, Quote, RequestStatus, Role, User
from .schemas import AuditOut, RequestInput, RequestOut

ID_ATTEMPTS = 5  # retries when a random reference or PR number collides with an existing one
APPROVED_CATEGORIES = {"laptop", "monitor", "software", "saas", "office equipment", "thiết bị văn phòng"}
# Requests in these states hold part of their cost center's budget.
COMMITTED_STATUSES = (RequestStatus.SOURCING, RequestStatus.PENDING_APPROVAL, RequestStatus.PR_CREATED)
OPEN_STATUSES = (
    RequestStatus.DRAFT,
    RequestStatus.POLICY_REVIEW,
    RequestStatus.SOURCING,
    RequestStatus.PENDING_APPROVAL,
    RequestStatus.NEEDS_INFO,
)


def audit(db: Session, request: PurchaseRequest, actor: User | None, event_type: str, message: str):
    db.add(AuditEvent(request_id=request.id, actor_id=actor.id if actor else None, event_type=event_type, message=message))


def reference() -> str:
    return f"PRQ-{utcnow():%Y%m%d}-{uuid4().hex[:6].upper()}"


def request_query():
    return select(PurchaseRequest).options(joinedload(PurchaseRequest.requester), selectinload(PurchaseRequest.quotes))


def scoped(query, user: User):
    """Requesters only ever see their own requests."""
    if user.role == Role.REQUESTER:
        return query.where(PurchaseRequest.requester_id == user.id)
    return query


def to_request_out(item: PurchaseRequest) -> RequestOut:
    return RequestOut(
        id=item.id,
        reference=item.reference,
        title=item.title,
        category=item.category,
        quantity=item.quantity,
        estimated_amount=item.estimated_amount,
        currency=item.currency,
        cost_center=item.cost_center,
        business_justification=item.business_justification,
        status=item.status,
        policy_result=item.policy_result,
        budget_available=item.budget_available,
        pr_number=item.pr_number,
        requester_id=item.requester_id,
        requester_name=item.requester.name,
        created_at=item.created_at,
        updated_at=item.updated_at,
        quotes=item.quotes,
    )


def visible_request(db: Session, request_id: int, user: User) -> PurchaseRequest:
    item = db.execute(request_query().where(PurchaseRequest.id == request_id)).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Purchase request not found")
    if user.role == Role.REQUESTER and item.requester_id != user.id:
        # Same answer as a missing id, so requesters cannot probe other people's requests.
        raise HTTPException(status_code=404, detail="Purchase request not found")
    return item


def reload(db: Session, item: PurchaseRequest, user: User) -> RequestOut:
    db.expire_all()
    return to_request_out(visible_request(db, item.id, user))


def _transition(db: Session, item: PurchaseRequest, expected: RequestStatus, new: RequestStatus, **values) -> None:
    """Move a request between states only if nobody else moved it first.

    The UPDATE carries the expected state in its WHERE clause, so two people clicking at the
    same time cannot both approve (or both select a quote): the second one gets a 409.
    """
    result = db.execute(
        update(PurchaseRequest)
        .where(PurchaseRequest.id == item.id, PurchaseRequest.status == expected)
        .values(status=new, updated_at=utcnow(), **values)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="The request was changed by someone else. Reload and try again."
        )
    db.refresh(item)


def _require_status(item: PurchaseRequest, expected: RequestStatus, detail: str) -> None:
    if item.status != expected:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def lock_cost_center(db: Session, cost_center: str) -> None:
    """Serialise budget decisions for one cost center.

    Writing the cost center row takes a row lock on PostgreSQL (and the database write lock on
    SQLite) until the transaction ends, so a second decision for the same cost center waits
    and then reads the budget the first one left, instead of both spending the same money.
    """
    db.execute(
        update(CostCenter)
        .where(CostCenter.code == cost_center)
        .values(lock_version=CostCenter.lock_version + 1)
        .execution_options(synchronize_session=False)
    )


def committed_amount(db: Session, cost_center: str, exclude_id: int | None = None) -> Decimal:
    """Budget already held by other requests of this cost center.

    A request holds its selected quote's total once one is chosen, otherwise its estimate.
    """
    amount = func.coalesce(Quote.total_amount, PurchaseRequest.estimated_amount)
    query = (
        select(func.coalesce(func.sum(amount), 0))
        .select_from(PurchaseRequest)
        .outerjoin(Quote, Quote.id == PurchaseRequest.selected_quote_id)
        .where(PurchaseRequest.cost_center == cost_center, PurchaseRequest.status.in_(COMMITTED_STATUSES))
    )
    if exclude_id is not None:
        query = query.where(PurchaseRequest.id != exclude_id)
    return Decimal(str(db.execute(query).scalar_one()))


def available_budget(db: Session, item: PurchaseRequest) -> Decimal:
    """Remaining budget for item's cost center. Call lock_cost_center first in a decision."""
    budget = db.execute(select(CostCenter.annual_budget).where(CostCenter.code == item.cost_center)).scalar_one_or_none()
    if budget is None:
        return Decimal(0)
    return max(Decimal(str(budget)) - committed_amount(db, item.cost_center, exclude_id=item.id), Decimal(0))


def create_request(db: Session, payload: RequestInput, user: User) -> PurchaseRequest:
    item = PurchaseRequest(
        reference=reference(), **payload.model_dump(), status=RequestStatus.POLICY_REVIEW, requester_id=user.id
    )
    db.add(item)
    db.flush()
    audit(db, item, user, "created", "Purchase request submitted for policy review.")
    return item


def resubmit_request(db: Session, item: PurchaseRequest, payload: RequestInput, user: User) -> PurchaseRequest:
    if item.requester_id != user.id:
        raise HTTPException(status_code=403, detail="Only the requester can update this request")
    _require_status(item, RequestStatus.NEEDS_INFO, "Only requests that need more information can be updated")
    _transition(
        db, item, RequestStatus.NEEDS_INFO, RequestStatus.POLICY_REVIEW,
        policy_result=None, budget_available=None, **payload.model_dump(),
    )  # fmt: skip
    audit(db, item, user, "resubmitted", "Requester updated the request and resubmitted it for policy review.")
    return item


def run_policy_check(db: Session, item: PurchaseRequest, actor: User) -> PurchaseRequest:
    _require_status(item, RequestStatus.POLICY_REVIEW, "Policy check only runs on requests waiting for policy review")
    normalized = item.category.strip().lower()
    lock_cost_center(db, item.cost_center)
    available = available_budget(db, item)
    category_ok = normalized in APPROVED_CATEGORIES
    budget_ok = item.estimated_amount <= available
    if category_ok and budget_ok:
        result = f"PASS: Policy {POLICY_VERSION}; category approved; budget available {available:,.0f} VND."
        _transition(
            db, item, RequestStatus.POLICY_REVIEW, RequestStatus.SOURCING, policy_result=result, budget_available=available
        )
        audit(db, item, actor, "policy_passed", "Policy and budget checks passed. Workflow moved to sourcing.")
    else:
        causes = []
        if not category_ok:
            causes.append("category requires policy exception")
        if not budget_ok:
            causes.append(f"estimated amount exceeds available budget ({available:,.0f} VND)")
        result = f"NEEDS_INFO: {'; '.join(causes)}."
        _transition(
            db, item, RequestStatus.POLICY_REVIEW, RequestStatus.NEEDS_INFO, policy_result=result, budget_available=available
        )
        audit(db, item, actor, "policy_blocked", result)
    return item


QUOTE_TEMPLATES = [
    ("Nexa Office", 282_000_000, 7, 36, "approved", 92),
    ("Aurora Tech", 276_000_000, 14, 24, "approved", 86),
    ("Delta Systems", 264_000_000, 21, 12, "review_required", 71),
]


def generate_quotes(db: Session, item: PurchaseRequest, actor: User) -> list[Quote]:
    """Simulated RFQ: three vendor quotes scaled to the requested quantity."""
    _require_status(item, RequestStatus.SOURCING, "Request must pass policy review before sourcing")
    if item.quotes:
        return item.quotes
    factor = max(item.quantity / 12, 0.4)
    quotes = [
        Quote(request_id=item.id, vendor_name=name, total_amount=Decimal(round(amount * factor)), delivery_days=days,
              warranty_months=warranty, compliance_status=compliance, score=score)
        for name, amount, days, warranty, compliance, score in QUOTE_TEMPLATES
    ]  # fmt: skip
    db.add_all(quotes)
    try:
        db.flush()
    except IntegrityError:
        # Someone else ran the RFQ at the same moment; theirs wins.
        db.rollback()
        db.expire_all()
        return list(db.execute(select(Quote).where(Quote.request_id == item.id).order_by(Quote.id)).scalars())
    audit(
        db, item, actor, "rfq_completed", "RFQ completed for Nexa Office, Aurora Tech and Delta Systems. Three quotes normalized."
    )
    return quotes


def select_quote(db: Session, item: PurchaseRequest, quote_id: int, actor: User) -> PurchaseRequest:
    _require_status(item, RequestStatus.SOURCING, "Request is not ready for quote selection")
    quote = next((q for q in item.quotes if q.id == quote_id), None)
    if not quote:
        raise HTTPException(status_code=404, detail="Quote does not belong to this request")
    if quote.compliance_status != "approved":
        raise HTTPException(status_code=409, detail="Selected vendor requires compliance review")
    lock_cost_center(db, item.cost_center)
    available = available_budget(db, item)
    if quote.total_amount > available:
        raise HTTPException(
            status_code=409,
            detail=f"Quote total {quote.total_amount:,.0f} VND exceeds the remaining budget of {available:,.0f} VND",
        )
    _transition(
        db, item, RequestStatus.SOURCING, RequestStatus.PENDING_APPROVAL,
        selected_quote_id=quote.id, budget_available=available,
    )  # fmt: skip
    for candidate in item.quotes:
        candidate.is_selected = candidate.id == quote.id
    audit(db, item, actor, "quote_selected", f"{quote.vendor_name} selected with score {quote.score:.0f}/100. Sent for approval.")
    return item


def decision(db: Session, item: PurchaseRequest, approved: bool, comment: str, actor: User) -> PurchaseRequest:
    _require_status(item, RequestStatus.PENDING_APPROVAL, "Request is not pending approval")
    now = utcnow()
    if approved:
        for _ in range(ID_ATTEMPTS):
            pr_number = f"PR-{now:%Y}-{uuid4().hex[:8].upper()}"
            try:
                with db.begin_nested():
                    _transition(
                        db, item, RequestStatus.PENDING_APPROVAL, RequestStatus.PR_CREATED, pr_number=pr_number, decided_at=now
                    )
                break
            except IntegrityError:
                continue  # PR number already used; draw another
        else:
            raise HTTPException(status_code=503, detail="Could not allocate a PR number. Please try again.")
        audit(db, item, actor, "approved", f"Approved. {pr_number} created in ERP simulation. Comment: {comment}")
    else:
        _transition(db, item, RequestStatus.PENDING_APPROVAL, RequestStatus.REJECTED, decided_at=now)
        audit(db, item, actor, "rejected", f"Rejected by approver. Comment: {comment}")
    return item


def audit_out(db: Session, item: PurchaseRequest) -> list[AuditOut]:
    events = db.execute(
        select(AuditEvent)
        .options(joinedload(AuditEvent.actor))
        .where(AuditEvent.request_id == item.id)
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
    ).scalars()
    return [
        AuditOut(id=e.id, event_type=e.event_type, message=e.message, created_at=e.created_at,
                 actor_name=e.actor.name if e.actor else "System")
        for e in events
    ]  # fmt: skip
