from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import limits
from ..agent import answer_procurement_question
from ..config import settings
from ..database import get_db
from ..models import PurchaseRequest, RequestStatus, Role, User
from ..schemas import (
    AgentMessageInput,
    AgentResponseOut,
    AuditOut,
    DecisionInput,
    QuoteOut,
    RequestInput,
    RequestOut,
    SelectQuoteInput,
)
from ..security import current_user, require_roles
from ..services import (
    audit,
    audit_out,
    create_request,
    decision,
    generate_quotes,
    reload,
    request_query,
    resubmit_request,
    run_policy_check,
    scoped,
    select_quote,
    to_request_out,
    visible_request,
)

router = APIRouter(prefix="/requests", tags=["purchase requests"])


@router.get("", response_model=list[RequestOut])
def list_requests(
    response: Response,
    status: RequestStatus | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    query = scoped(request_query(), user)
    count_query = scoped(select(func.count(PurchaseRequest.id)), user)
    if status is not None:
        query = query.where(PurchaseRequest.status == status)
        count_query = count_query.where(PurchaseRequest.status == status)
    response.headers["X-Total-Count"] = str(db.execute(count_query).scalar_one())
    items = db.execute(
        query.order_by(PurchaseRequest.updated_at.desc(), PurchaseRequest.id.desc()).limit(limit).offset(offset)
    ).scalars()
    return [to_request_out(item) for item in items]


@router.post("", response_model=RequestOut, status_code=201)
def create(payload: RequestInput, db: Session = Depends(get_db), user: User = Depends(require_roles(Role.REQUESTER))):
    item = create_request(db, payload, user)
    db.commit()
    return reload(db, item, user)


@router.get("/{request_id}", response_model=RequestOut)
def get_request(request_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return to_request_out(visible_request(db, request_id, user))


@router.put("/{request_id}", response_model=RequestOut)
def resubmit(
    request_id: int, payload: RequestInput, db: Session = Depends(get_db), user: User = Depends(require_roles(Role.REQUESTER))
):
    item = visible_request(db, request_id, user)
    resubmit_request(db, item, payload, user)
    db.commit()
    return reload(db, item, user)


@router.post("/{request_id}/agent", response_model=AgentResponseOut)
def ask_agent(request_id: int, payload: AgentMessageInput, db: Session = Depends(get_db), user: User = Depends(current_user)):
    item = visible_request(db, request_id, user)
    limits.agent_per_minute.hit(f"user:{user.id}")
    limits.agent_per_day.hit(f"user:{user.id}")
    limits.agent_global_per_day.hit("all")
    # The model call can take a while. Detach the loaded rows and end the read transaction so
    # the database connection goes back to the pool instead of waiting on OpenAI.
    db.expunge_all()
    db.rollback()
    answer, tools_used = answer_procurement_question(item, user, payload.message)
    audit(
        db,
        item,
        user,
        "agent_consulted",
        f"AI Procurement Agent consulted request data using: {', '.join(tools_used) or 'no tools'}.",
    )
    db.commit()
    return AgentResponseOut(answer=answer, model=settings.openai_model, tools_used=tools_used)


@router.post("/{request_id}/policy-check", response_model=RequestOut)
def policy_check(request_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(Role.PROCUREMENT))):
    item = visible_request(db, request_id, user)
    run_policy_check(db, item, user)
    db.commit()
    return reload(db, item, user)


@router.post("/{request_id}/quotes", response_model=list[QuoteOut])
def create_quotes(request_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(Role.PROCUREMENT))):
    item = visible_request(db, request_id, user)
    quotes = generate_quotes(db, item, user)
    db.commit()
    return [QuoteOut.model_validate(quote) for quote in quotes]


@router.post("/{request_id}/select-quote", response_model=RequestOut)
def choose_quote(
    request_id: int,
    payload: SelectQuoteInput,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(Role.PROCUREMENT)),
):
    item = visible_request(db, request_id, user)
    select_quote(db, item, payload.quote_id, user)
    db.commit()
    return reload(db, item, user)


@router.post("/{request_id}/approve", response_model=RequestOut)
def approve(
    request_id: int, payload: DecisionInput, db: Session = Depends(get_db), user: User = Depends(require_roles(Role.APPROVER))
):
    item = visible_request(db, request_id, user)
    decision(db, item, True, payload.comment, user)
    db.commit()
    return reload(db, item, user)


@router.post("/{request_id}/reject", response_model=RequestOut)
def reject(
    request_id: int, payload: DecisionInput, db: Session = Depends(get_db), user: User = Depends(require_roles(Role.APPROVER))
):
    item = visible_request(db, request_id, user)
    decision(db, item, False, payload.comment, user)
    db.commit()
    return reload(db, item, user)


@router.get("/{request_id}/audit", response_model=list[AuditOut])
def get_audit(request_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    item = visible_request(db, request_id, user)
    return audit_out(db, item)
