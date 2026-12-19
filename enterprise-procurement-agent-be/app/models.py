from datetime import datetime
from decimal import Decimal
from enum import Enum

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint, text
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base, utcnow

# Money is exact: 18 digits with 2 decimals covers any VND amount the app accepts.
Money = Numeric(18, 2)


class Role(str, Enum):
    REQUESTER = "requester"
    PROCUREMENT = "procurement"
    APPROVER = "approver"


class RequestStatus(str, Enum):
    DRAFT = "draft"
    POLICY_REVIEW = "policy_review"
    SOURCING = "sourcing"
    PENDING_APPROVAL = "pending_approval"
    PR_CREATED = "pr_created"
    REJECTED = "rejected"
    NEEDS_INFO = "needs_info"


def _enum(enum_class: type[Enum]) -> SqlEnum:
    # Stored as plain text, so adding a value later needs no ALTER TYPE on PostgreSQL.
    return SqlEnum(enum_class, native_enum=False, length=32)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(_enum(Role))
    department: Mapped[str] = mapped_column(String(80))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    # Bumped on password change, role change or disable: every token issued before stops working.
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))


class CostCenter(Base):
    __tablename__ = "cost_centers"
    code: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    annual_budget: Mapped[Decimal] = mapped_column(Money)
    # Written at the start of every budget decision, so two decisions for the same cost
    # center run one after the other instead of both spending the same money.
    lock_version: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))


class PurchaseRequest(Base):
    __tablename__ = "purchase_requests"
    # Unique index rather than a constraint so it can be added to existing SQLite tables.
    __table_args__ = (Index("uq_purchase_requests_pr_number", "pr_number", unique=True),)
    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(100))
    quantity: Mapped[int] = mapped_column(Integer)
    estimated_amount: Mapped[Decimal] = mapped_column(Money)
    currency: Mapped[str] = mapped_column(String(8), default="VND")
    cost_center: Mapped[str] = mapped_column(String(80))
    business_justification: Mapped[str] = mapped_column(Text)
    status: Mapped[RequestStatus] = mapped_column(_enum(RequestStatus), default=RequestStatus.DRAFT)
    policy_result: Mapped[str | None] = mapped_column(Text, nullable=True)
    budget_available: Mapped[Decimal | None] = mapped_column(Money, nullable=True)
    pr_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    requester_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    selected_quote_id: Mapped[int | None] = mapped_column(
        ForeignKey("quotes.id", use_alter=True, name="fk_purchase_requests_selected_quote"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    requester: Mapped[User] = relationship(foreign_keys=[requester_id])
    quotes: Mapped[list["Quote"]] = relationship(back_populates="request", foreign_keys="Quote.request_id", order_by="Quote.id")
    audit_events: Mapped[list["AuditEvent"]] = relationship(back_populates="request", cascade="all, delete-orphan")


class Quote(Base):
    __tablename__ = "quotes"
    # One quote per vendor per request, so two concurrent RFQ runs cannot duplicate them.
    __table_args__ = (UniqueConstraint("request_id", "vendor_name", name="uq_quotes_request_vendor"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("purchase_requests.id"), index=True)
    vendor_name: Mapped[str] = mapped_column(String(160))
    total_amount: Mapped[Decimal] = mapped_column(Money)
    delivery_days: Mapped[int] = mapped_column(Integer)
    warranty_months: Mapped[int] = mapped_column(Integer)
    compliance_status: Mapped[str] = mapped_column(String(32))
    score: Mapped[float] = mapped_column()
    is_selected: Mapped[bool] = mapped_column(default=False)
    request: Mapped[PurchaseRequest] = relationship(back_populates="quotes", foreign_keys=[request_id])


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("purchase_requests.id"), index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    event_type: Mapped[str] = mapped_column(String(80))
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    request: Mapped[PurchaseRequest] = relationship(back_populates="audit_events")
    actor: Mapped[User | None] = relationship(foreign_keys=[actor_id])
