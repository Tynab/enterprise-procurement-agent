"""Runtime settings, read once from environment variables.

ENVIRONMENT decides the safe defaults. Anything other than "development" or "test"
(including an unset value) is treated as production: a strong JWT_SECRET is required,
demo accounts are not created and self-registration is off unless enabled explicitly.
"""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
POLICY_VERSION = "2.4"
DEV_JWT_SECRET = "dev-only-insecure-secret-do-not-use-in-production"
NON_PRODUCTION = {"development", "dev", "local", "test"}


class SettingsError(RuntimeError):
    """Raised when the configuration is not safe to start with."""


def _bool(value: str | None, default: bool) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _int(value: str | None, default: int) -> int:
    if value is None or value.strip() == "":
        return default
    return int(value)


def _list(value: str | None, default: str) -> list[str]:
    raw = default if value is None else value
    return [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    environment: str
    database_url: str
    jwt_secret: str
    access_token_minutes: int
    cors_origins: list[str]
    seed_demo_data: bool
    allow_registration: bool
    enable_api_docs: bool
    password_hash_iterations: int
    login_rate_limit_per_minute: int
    register_rate_limit_per_hour: int
    agent_rate_limit_per_minute: int
    agent_rate_limit_per_day: int
    openai_api_key: str | None
    openai_model: str
    openai_timeout_seconds: int
    openai_max_output_tokens: int
    warnings: list[str] = field(default_factory=list)

    @property
    def is_production(self) -> bool:
        return self.environment not in NON_PRODUCTION


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    env = os.environ if env is None else env
    environment = (env.get("ENVIRONMENT") or "production").strip().lower()
    production = environment not in NON_PRODUCTION

    jwt_secret = (env.get("JWT_SECRET") or "").strip()
    if not jwt_secret and not production:
        jwt_secret = DEV_JWT_SECRET

    settings = Settings(
        environment=environment,
        database_url=env.get("DATABASE_URL") or f"sqlite:///{BASE_DIR / 'procurement.db'}",
        jwt_secret=jwt_secret,
        access_token_minutes=_int(env.get("ACCESS_TOKEN_MINUTES"), 480),
        cors_origins=_list(env.get("CORS_ORIGINS"), "http://localhost:3000,http://127.0.0.1:3000"),
        seed_demo_data=_bool(env.get("SEED_DEMO_DATA"), not production),
        allow_registration=_bool(env.get("ALLOW_REGISTRATION"), not production),
        enable_api_docs=_bool(env.get("ENABLE_API_DOCS"), not production),
        password_hash_iterations=_int(env.get("PASSWORD_HASH_ITERATIONS"), 600_000),
        login_rate_limit_per_minute=_int(env.get("LOGIN_RATE_LIMIT_PER_MINUTE"), 10),
        register_rate_limit_per_hour=_int(env.get("REGISTER_RATE_LIMIT_PER_HOUR"), 10),
        agent_rate_limit_per_minute=_int(env.get("AGENT_RATE_LIMIT_PER_MINUTE"), 6),
        agent_rate_limit_per_day=_int(env.get("AGENT_RATE_LIMIT_PER_DAY"), 100),
        openai_api_key=(env.get("OPENAI_API_KEY") or "").strip() or None,
        openai_model=(env.get("OPENAI_MODEL") or "gpt-5.4-mini").strip(),
        openai_timeout_seconds=_int(env.get("OPENAI_TIMEOUT_SECONDS"), 45),
        openai_max_output_tokens=_int(env.get("OPENAI_MAX_OUTPUT_TOKENS"), 1500),
    )
    validate_settings(settings)
    return settings


def validate_settings(settings: Settings) -> None:
    if "*" in settings.cors_origins:
        raise SettingsError("CORS_ORIGINS must list explicit origins, not '*'.")
    if settings.password_hash_iterations < 1_000:
        raise SettingsError("PASSWORD_HASH_ITERATIONS is too low.")
    if not settings.is_production:
        if settings.jwt_secret == DEV_JWT_SECRET:
            settings.warnings.append("Using the built-in development JWT secret.")
        return
    if len(settings.jwt_secret) < 32 or settings.jwt_secret == DEV_JWT_SECRET:
        raise SettingsError(
            "JWT_SECRET must be set to a random value of at least 32 characters in production "
            "(for example: python -c 'import secrets; print(secrets.token_urlsafe(48))')."
        )
    if settings.seed_demo_data:
        raise SettingsError(
            "SEED_DEMO_DATA creates accounts with a public password and is not allowed in production. "
            "Set ENVIRONMENT=development for a demo deployment."
        )
    if settings.password_hash_iterations < 200_000:
        raise SettingsError("PASSWORD_HASH_ITERATIONS must be at least 200000 in production.")


settings = load_settings()
