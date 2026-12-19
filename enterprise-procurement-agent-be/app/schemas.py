import re
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, field_validator

from .models import RequestStatus, Role

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_AMOUNT = 1_000_000_000_000  # 1,000 billion VND; anything larger is a typo, not a purchase.


def _as_utc(value: datetime) -> str:
    """Database timestamps are naive UTC. Send them with an explicit offset so browsers
    in other time zones (Vietnam is UTC+7) do not read them as local time."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.isoformat()


UtcDatetime = Annotated[datetime, PlainSerializer(_as_utc, return_type=str)]


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class LoginInput(Input):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class RegisterInput(Input):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=10, max_length=128)
    department: str = Field(min_length=2, max_length=80)

    @field_validator("email")
    @classmethod
    def valid_email(cls, value: str) -> str:
        if not EMAIL_PATTERN.match(value):
            raise ValueError("Enter a valid email address")
        return value.lower()


class ChangePasswordInput(Input):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: str
    role: Role
    department: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class RequestInput(Input):
    title: str = Field(min_length=4, max_length=200)
    category: str = Field(min_length=2, max_length=100)
    quantity: int = Field(gt=0, le=10_000)
    estimated_amount: Decimal = Field(gt=0, le=MAX_AMOUNT, max_digits=18, decimal_places=2, allow_inf_nan=False)
    cost_center: str = Field(min_length=2, max_length=80)
    business_justification: str = Field(min_length=10, max_length=4000)

    @field_validator("cost_center")
    @classmethod
    def upper_cost_center(cls, value: str) -> str:
        return value.upper()


# Kept for compatibility with the original name.
CreateRequestInput = RequestInput


class QuoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    vendor_name: str
    total_amount: float
    delivery_days: int
    warranty_months: int
    compliance_status: str
    score: float
    is_selected: bool


class AuditOut(BaseModel):
    id: int
    event_type: str
    message: str
    created_at: UtcDatetime
    actor_name: str | None = None


class RequestOut(BaseModel):
    id: int
    reference: str
    title: str
    category: str
    quantity: int
    estimated_amount: float
    currency: str
    cost_center: str
    business_justification: str
    status: RequestStatus
    policy_result: str | None
    budget_available: float | None
    pr_number: str | None
    requester_id: int
    requester_name: str
    created_at: UtcDatetime
    updated_at: UtcDatetime
    quotes: list[QuoteOut] = []


class DecisionInput(Input):
    comment: str = Field(min_length=3, max_length=1000)


class SelectQuoteInput(Input):
    quote_id: int


class AgentMessageInput(Input):
    message: str = Field(min_length=3, max_length=3000)


class AgentResponseOut(BaseModel):
    answer: str
    model: str
    tools_used: list[str]


class DashboardOut(BaseModel):
    total_open: int
    pending_approval: int
    pr_created_this_month: int
    policy_exception_rate: float
    recent_requests: list[RequestOut]


class HealthOut(BaseModel):
    status: str
    database: str
