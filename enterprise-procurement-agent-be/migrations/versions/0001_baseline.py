"""Baseline: the schema that create_all produced before migrations existed.

Revision ID: 0001
Revises:
Create Date: 2026-12-19
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

ROLE = sa.Enum("REQUESTER", "PROCUREMENT", "APPROVER", name="role")
STATUS = sa.Enum(
    "DRAFT", "POLICY_REVIEW", "SOURCING", "PENDING_APPROVAL", "PR_CREATED", "REJECTED", "NEEDS_INFO", name="requeststatus"
)


def upgrade() -> None:
    sqlite = op.get_bind().dialect.name == "sqlite"
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", ROLE, nullable=False),
        sa.Column("department", sa.String(80), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    # purchase_requests and quotes reference each other. SQLite accepts the forward
    # reference inline; PostgreSQL gets the constraint once both tables exist.
    extra = []
    if sqlite:
        extra.append(sa.ForeignKeyConstraint(["selected_quote_id"], ["quotes.id"], name="fk_purchase_requests_selected_quote"))
    op.create_table(
        "purchase_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("reference", sa.String(32), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("estimated_amount", sa.Float(), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False),
        sa.Column("cost_center", sa.String(80), nullable=False),
        sa.Column("business_justification", sa.Text(), nullable=False),
        sa.Column("status", STATUS, nullable=False),
        sa.Column("policy_result", sa.Text(), nullable=True),
        sa.Column("budget_available", sa.Float(), nullable=True),
        sa.Column("pr_number", sa.String(32), nullable=True),
        sa.Column("requester_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("selected_quote_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        *extra,
    )
    op.create_index("ix_purchase_requests_reference", "purchase_requests", ["reference"], unique=True)
    op.create_index("ix_purchase_requests_requester_id", "purchase_requests", ["requester_id"])

    op.create_table(
        "quotes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("request_id", sa.Integer(), sa.ForeignKey("purchase_requests.id"), nullable=False),
        sa.Column("vendor_name", sa.String(160), nullable=False),
        sa.Column("total_amount", sa.Float(), nullable=False),
        sa.Column("delivery_days", sa.Integer(), nullable=False),
        sa.Column("warranty_months", sa.Integer(), nullable=False),
        sa.Column("compliance_status", sa.String(32), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("is_selected", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("request_id", "vendor_name", name="uq_quotes_request_vendor"),
    )
    op.create_index("ix_quotes_request_id", "quotes", ["request_id"])
    if not sqlite:
        op.create_foreign_key("fk_purchase_requests_selected_quote", "purchase_requests", "quotes", ["selected_quote_id"], ["id"])

    op.create_table(
        "audit_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("request_id", sa.Integer(), sa.ForeignKey("purchase_requests.id"), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("event_type", sa.String(80), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_audit_events_request_id", "audit_events", ["request_id"])


def downgrade() -> None:
    sqlite = op.get_bind().dialect.name == "sqlite"
    op.drop_table("audit_events")
    if not sqlite:
        op.drop_constraint("fk_purchase_requests_selected_quote", "purchase_requests", type_="foreignkey")
    op.drop_table("quotes")
    op.drop_table("purchase_requests")
    op.drop_table("users")
    if not sqlite:
        STATUS.drop(op.get_bind(), checkfirst=True)
        ROLE.drop(op.get_bind(), checkfirst=True)
