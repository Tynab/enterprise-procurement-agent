import pytest

from app.config import DEV_JWT_SECRET, SettingsError, load_settings
from app.database import normalize_database_url

STRONG = "x" * 40


def test_unset_environment_is_production_and_needs_a_secret():
    with pytest.raises(SettingsError, match="JWT_SECRET"):
        load_settings({})


def test_production_rejects_short_or_dev_secret():
    for secret in ("short", DEV_JWT_SECRET):
        with pytest.raises(SettingsError):
            load_settings({"ENVIRONMENT": "production", "JWT_SECRET": secret})


def test_production_defaults_are_closed():
    settings = load_settings({"ENVIRONMENT": "production", "JWT_SECRET": STRONG})
    assert settings.is_production
    assert not settings.seed_demo_data
    assert not settings.allow_registration
    assert not settings.enable_api_docs


def test_production_refuses_demo_accounts():
    with pytest.raises(SettingsError, match="SEED_DEMO_DATA"):
        load_settings({"ENVIRONMENT": "production", "JWT_SECRET": STRONG, "SEED_DEMO_DATA": "true"})


def test_production_refuses_weak_password_hashing():
    with pytest.raises(SettingsError, match="PASSWORD_HASH_ITERATIONS"):
        load_settings({"ENVIRONMENT": "production", "JWT_SECRET": STRONG, "PASSWORD_HASH_ITERATIONS": "5000"})


def test_development_is_open_and_warns_about_secret():
    settings = load_settings({"ENVIRONMENT": "development"})
    assert settings.seed_demo_data and settings.allow_registration and settings.enable_api_docs
    assert settings.jwt_secret == DEV_JWT_SECRET
    assert settings.warnings


def test_wildcard_cors_is_rejected():
    with pytest.raises(SettingsError, match="CORS"):
        load_settings({"ENVIRONMENT": "development", "CORS_ORIGINS": "*"})


def test_cors_origins_are_trimmed():
    settings = load_settings({"ENVIRONMENT": "development", "CORS_ORIGINS": " http://a.test/ , http://b.test "})
    assert settings.cors_origins == ["http://a.test", "http://b.test"]


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("postgres://u:p@h/db", "postgresql+psycopg://u:p@h/db"),
        ("postgresql://u:p@h/db", "postgresql+psycopg://u:p@h/db"),
        ("postgresql+psycopg://u:p@h/db", "postgresql+psycopg://u:p@h/db"),
        ("sqlite:///x.db", "sqlite:///x.db"),
    ],
)
def test_database_url_normalisation(url, expected):
    assert normalize_database_url(url) == expected
