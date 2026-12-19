from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from ..database import get_db, utcnow
from ..models import PurchaseRequest, RequestStatus, User
from ..schemas import DashboardOut
from ..security import current_user
from ..services import OPEN_STATUSES, request_query, scoped, to_request_out

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardOut)
def dashboard(db: Session = Depends(get_db), user: User = Depends(current_user)):
    now = utcnow()
    month_start = datetime(now.year, now.month, 1)
    status = PurchaseRequest.status
    counts = db.execute(
        scoped(
            select(
                func.count(PurchaseRequest.id),
                func.coalesce(func.sum(case((status.in_(OPEN_STATUSES), 1), else_=0)), 0),
                func.coalesce(func.sum(case((status == RequestStatus.PENDING_APPROVAL, 1), else_=0)), 0),
                func.coalesce(func.sum(case(((status == RequestStatus.PR_CREATED) & (PurchaseRequest.updated_at >= month_start), 1), else_=0)), 0),
                func.coalesce(func.sum(case((status == RequestStatus.NEEDS_INFO, 1), else_=0)), 0),
            ),
            user,
        )
    ).one()  # fmt: skip
    total, open_count, pending, created, exceptions = (int(value) for value in counts)
    recent = db.execute(
        scoped(request_query(), user).order_by(PurchaseRequest.updated_at.desc(), PurchaseRequest.id.desc()).limit(5)
    ).scalars()
    return DashboardOut(
        total_open=open_count,
        pending_approval=pending,
        pr_created_this_month=created,
        policy_exception_rate=round(exceptions / total * 100, 1) if total else 0,
        recent_requests=[to_request_out(item) for item in recent],
    )
