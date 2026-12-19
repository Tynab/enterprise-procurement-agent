"""Database migrations (Alembic), run at startup or with `python -m app.manage migrate`."""

import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from .config import settings
from .database import normalize_database_url

logger = logging.getLogger(__name__)
MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"
ADVISORY_LOCK_ID = 7_342_001  # any constant; only migration runs take it


def migration_engine(url: str):
    # No foreign-key PRAGMA here: SQLite migrations may rebuild tables that reference each other.
    return create_engine(normalize_database_url(url))


def alembic_config(connection=None) -> Config:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    if connection is not None:
        config.attributes["connection"] = connection
    return config


def run_migrations(url: str | None = None) -> None:
    """Bring the database to the latest schema.

    Databases created before migrations existed (by create_all) are stamped first: at the
    baseline if they lack the newer columns, otherwise at the latest revision.
    """
    engine = migration_engine(url or settings.database_url)
    try:
        with engine.begin() as connection:
            if connection.dialect.name == "postgresql":
                # Several API replicas may start together; only one migrates at a time.
                connection.execute(text("SELECT pg_advisory_xact_lock(:id)"), {"id": ADVISORY_LOCK_ID})
            config = alembic_config(connection)
            inspector = inspect(connection)
            tables = set(inspector.get_table_names())
            if "users" in tables and "alembic_version" not in tables:
                columns = {column["name"] for column in inspector.get_columns("users")}
                target = "head" if "token_version" in columns else "0001"
                logger.info("Existing database without migration history: stamping at %s", target)
                command.stamp(config, target)
            command.upgrade(config, "head")
    finally:
        engine.dispose()
