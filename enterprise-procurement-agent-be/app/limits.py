from .config import settings
from .ratelimit import RateLimiter

# Keyed on email and client together: a stranger cannot lock someone else out by guessing
# their password from another machine, and one machine cannot try many passwords.
login_by_account = RateLimiter(
    settings.login_rate_limit_per_minute, 60, "Too many sign-in attempts. Please wait a minute and try again."
)
# Wider limit per client address, so one machine cannot spray many accounts.
login_by_client = RateLimiter(
    settings.login_rate_limit_per_minute * 5, 60, "Too many sign-in attempts. Please wait a minute and try again."
)
register_by_client = RateLimiter(
    settings.register_rate_limit_per_hour, 3600, "Too many accounts created from this address. Try again later."
)
agent_per_minute = RateLimiter(
    settings.agent_rate_limit_per_minute, 60, "You are asking the AI agent too quickly. Please wait a minute."
)
agent_per_day = RateLimiter(
    settings.agent_rate_limit_per_day, 86_400, "You have reached today's AI agent limit. Try again tomorrow."
)
# Caps total OpenAI spend per day, whatever the number of accounts.
agent_global_per_day = RateLimiter(
    settings.agent_global_daily_limit,
    86_400,
    "The AI agent has reached its daily limit for the organisation. Try again tomorrow.",
)

ALL = [login_by_account, login_by_client, register_by_client, agent_per_minute, agent_per_day, agent_global_per_day]


def reset_all() -> None:
    for limiter in ALL:
        limiter.reset()


def client_key(request) -> str:
    """Client address. Behind a reverse proxy, set FORWARDED_ALLOW_IPS to the proxy's address so
    uvicorn takes the real client from X-Forwarded-For; otherwise every user shares one key."""
    return request.client.host if request.client else "unknown"
