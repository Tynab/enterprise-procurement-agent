"""Account controls, cost center budgets, exact money, decision time, unique PR numbers.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-19
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

MONEY_COLUMNS = [
    ("purchase_requests", "estimated_amount"),
    ("purchase_requests", "budget_available"),
    ("quotes", "total_amount"),
]
# The budgets the app had hard-coded before they moved into the database.
LEGACY_BUDGETS = [("PRODUCT", "Product", 420_000_000), ("ENGINEERING", "Engineering", 650_000_000), ("HR", "HR", 180_000_000)]


def upgrade() -> None:
    bind = op.get_bind()
    postgres = bind.dialect.name == "postgresql"

    op.add_column("users", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")))
    op.add_column("users", sa.Column("token_version", sa.Integer(), nullable=False, server_default=sa.text("0")))

    cost_centers = op.create_table(
        "cost_centers",
        sa.Column("code", sa.String(80), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("annual_budget", sa.Numeric(18, 2), nullable=False),
        sa.Column("lock_version", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )
    # Existing installations keep the budgets they were running with. A fresh database starts
    # empty and gets its budgets from `python -m app.manage set-budget` (or the demo seed).
    if bind.execute(sa.text("SELECT COUNT(*) FROM purchase_requests")).scalar_one():
        op.bulk_insert(
            cost_centers, [{"code": c, "name": n, "annual_budget": b, "lock_version": 0} for c, n, b in LEGACY_BUDGETS]
        )

    op.add_column("purchase_requests", sa.Column("decided_at", sa.DateTime(), nullable=True))
    op.execute(
        "UPDATE purchase_requests SET decided_at = updated_at WHERE status IN ('PR_CREATED', 'REJECTED') AND decided_at IS NULL"
    )
    op.create_index("uq_purchase_requests_pr_number", "purchase_requests", ["pr_number"], unique=True)

    if postgres:
        # SQLite keeps whatever type a value has, so only PostgreSQL needs its columns changed.
        for table, column in MONEY_COLUMNS:
            op.alter_column(table, column, type_=sa.Numeric(18, 2), postgresql_using=f"{column}::numeric(18,2)")
        op.alter_column("users", "role", type_=sa.String(32), postgresql_using="role::text")
        op.alter_column("purchase_requests", "status", type_=sa.String(32), postgresql_using="status::text")
        op.execute("DROP TYPE IF EXISTS role")
        op.execute("DROP TYPE IF EXISTS requeststatus")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        role = sa.Enum("REQUESTER", "PROCUREMENT", "APPROVER", name="role")
        status = sa.Enum(
            "DRAFT", "POLICY_REVIEW", "SOURCING", "PENDING_APPROVAL", "PR_CREATED", "REJECTED", "NEEDS_INFO", name="requeststatus"
        )
        role.create(bind)
        status.create(bind)
        op.alter_column("users", "role", type_=role, postgresql_using="role::role")
        op.alter_column("purchase_requests", "status", type_=status, postgresql_using="status::requeststatus")
        for table, column in MONEY_COLUMNS:
            op.alter_column(table, column, type_=sa.Float(), postgresql_using=f"{column}::double precision")
    op.drop_index("uq_purchase_requests_pr_number", table_name="purchase_requests")
    with op.batch_alter_table("purchase_requests") as batch:
        batch.drop_column("decided_at")
    op.drop_table("cost_centers")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("token_version")
        batch.drop_column("is_active")
