import os
import tempfile
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from app import migrate
from app.database import Base, normalize_database_url


@pytest.fixture
def empty_database_url():
    """A database with nothing in it: the PostgreSQL test database wiped, or a new SQLite file."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        yield f"sqlite:///{Path(tempfile.mkdtemp()) / 'migrations.db'}"
        return

    def wipe():
        engine = create_engine(normalize_database_url(url))
        with engine.begin() as connection:
            connection.execute(text("DROP SCHEMA public CASCADE"))
            connection.execute(text("CREATE SCHEMA public"))
        engine.dispose()

    wipe()
    yield url
    wipe()


def schema_diff(url: str):
    engine = create_engine(normalize_database_url(url))
    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": connection.dialect.name != "sqlite"})
        diff = compare_metadata(context, Base.metadata)
    engine.dispose()
    return diff


def test_migrations_build_the_same_schema_as_the_models(empty_database_url):
    migrate.run_migrations(empty_database_url)
    migrate.run_migrations(empty_database_url)  # running twice is a no-op
    assert schema_diff(empty_database_url) == []


def test_database_from_before_migrations_is_upgraded_with_its_data(empty_database_url):
    # Build the schema the previous release created with create_all, then forget the history.
    from alembic import command

    engine = migrate.migration_engine(empty_database_url)
    with engine.begin() as connection:
        command.upgrade(migrate.alembic_config(connection), "0001")
        connection.execute(text("DROP TABLE alembic_version"))
        connection.execute(
            text(
                "INSERT INTO users (id, name, email, password_hash, role, department) "
                "VALUES (1, 'Mai', 'mai@acme.local', 'x', 'REQUESTER', 'Product')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO purchase_requests (id, reference, title, category, quantity, estimated_amount, currency, "
                "cost_center, business_justification, status, requester_id, pr_number, created_at, updated_at) VALUES "
                "(1, 'PRQ-1', 'Laptop', 'laptop', 2, 1234567.5, 'VND', 'PRODUCT', 'justification', 'PR_CREATED', 1, "
                "'PR-2026-OLD', '2026-12-01 01:00:00', '2026-12-02 02:00:00')"
            )
        )
    engine.dispose()

    migrate.run_migrations(empty_database_url)

    assert schema_diff(empty_database_url) == []
    engine = create_engine(normalize_database_url(empty_database_url))
    with engine.connect() as connection:
        row = connection.execute(text("SELECT status, estimated_amount, decided_at FROM purchase_requests")).one()
        user = connection.execute(text("SELECT role, is_active, token_version FROM users")).one()
        budgets = connection.execute(text("SELECT code FROM cost_centers ORDER BY code")).scalars().all()
        assert "alembic_version" in inspect(connection).get_table_names()
    engine.dispose()
    assert row.status == "PR_CREATED"
    assert float(row.estimated_amount) == 1234567.5
    assert str(row.decided_at).startswith("2026-12-02 02:00:00")
    assert (user.role, bool(user.is_active), user.token_version) == ("REQUESTER", True, 0)
    assert budgets == ["ENGINEERING", "HR", "PRODUCT"]  # the budgets it was running with


def test_fresh_database_starts_without_budgets(empty_database_url):
    migrate.run_migrations(empty_database_url)
    engine = create_engine(normalize_database_url(empty_database_url))
    with engine.connect() as connection:
        assert connection.execute(text("SELECT COUNT(*) FROM cost_centers")).scalar_one() == 0
    engine.dispose()


def test_database_made_by_create_all_is_stamped_at_head(empty_database_url):
    engine = create_engine(normalize_database_url(empty_database_url))
    Base.metadata.create_all(engine)
    engine.dispose()
    migrate.run_migrations(empty_database_url)
    assert schema_diff(empty_database_url) == []
