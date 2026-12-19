"""Password hashing and signed access tokens, using only the standard library."""

import base64
import hashlib
import hmac
import json
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .models import Role, User

HASH_SCHEME = "pbkdf2_sha256"
# Hashes written by the first version of the app: one salt shared by every user.
LEGACY_SALT = b"demo-salt-replace-in-production"
LEGACY_ITERATIONS = 200_000

bearer = HTTPBearer(auto_error=False)


def hash_password(password: str, iterations: int | None = None) -> str:
    iterations = iterations or settings.password_hash_iterations
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"{HASH_SCHEME}${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, password_hash: str) -> bool:
    if password_hash.startswith(f"{HASH_SCHEME}$"):
        try:
            _, iterations, salt_hex, digest_hex = password_hash.split("$")
            digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), int(iterations))
        except ValueError:
            return False
        return hmac.compare_digest(digest.hex(), digest_hex)
    legacy = hashlib.pbkdf2_hmac("sha256", password.encode(), LEGACY_SALT, LEGACY_ITERATIONS).hex()
    return hmac.compare_digest(legacy, password_hash)


def revoke_tokens(user: User) -> None:
    user.token_version = (user.token_version or 0) + 1


def needs_rehash(password_hash: str) -> bool:
    if not password_hash.startswith(f"{HASH_SCHEME}$"):
        return True
    try:
        return int(password_hash.split("$")[1]) < settings.password_hash_iterations
    except (IndexError, ValueError):
        return True


# A real hash to compare against when the email is unknown, so the response time
# does not reveal which emails have accounts.
_DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


def burn_password_check(password: str) -> None:
    verify_password(password, _DUMMY_HASH)


def _sign(encoded: str) -> str:
    return hmac.new(settings.jwt_secret.encode(), encoded.encode(), hashlib.sha256).hexdigest()


def create_token(user: User, now: datetime | None = None) -> str:
    now = now or datetime.now(UTC)
    expires = now + timedelta(minutes=settings.access_token_minutes)
    payload = {
        "sub": str(user.id),
        "ver": user.token_version or 0,
        "role": user.role.value,
        "iat": int(now.timestamp()),
        "exp": int(expires.timestamp()),
    }
    encoded = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    return f"{encoded}.{_sign(encoded)}"


def decode_token(token: str) -> tuple[int, int]:
    """Return (user id, token version) from a valid token, or raise ValueError."""
    encoded, signature = token.rsplit(".", 1)
    if not hmac.compare_digest(signature, _sign(encoded)):
        raise ValueError("Invalid signature")
    payload = json.loads(base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)))
    if int(payload["exp"]) <= int(datetime.now(UTC).timestamp()):
        raise ValueError("Expired token")
    return int(payload["sub"]), int(payload.get("ver", 0))


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail, headers={"WWW-Authenticate": "Bearer"})


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if credentials is None:
        raise _unauthorized("Not authenticated")
    try:
        user_id, version = decode_token(credentials.credentials)
    except (ValueError, TypeError, KeyError, UnicodeDecodeError, json.JSONDecodeError):
        raise _unauthorized("Invalid or expired access token") from None
    user = db.get(User, user_id)
    # A disabled account, or a token issued before a password/role change, no longer works.
    if not user or not user.is_active or (user.token_version or 0) != version:
        raise _unauthorized("Invalid or expired access token")
    return user


def require_roles(*roles: Role):
    def dependency(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have permission for this action")
        return user

    return dependency
