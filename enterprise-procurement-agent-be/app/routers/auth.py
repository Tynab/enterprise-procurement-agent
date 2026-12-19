from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import limits
from ..config import settings
from ..database import get_db
from ..models import Role, User
from ..schemas import ChangePasswordInput, LoginInput, RegisterInput, TokenOut, UserOut
from ..security import (
    burn_password_check,
    create_token,
    current_user,
    hash_password,
    needs_rehash,
    revoke_tokens,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenOut)
def login(payload: LoginInput, request: Request, db: Session = Depends(get_db)):
    email = payload.email.lower()
    client = limits.client_key(request)
    limits.login_by_client.hit(client)
    limits.login_by_account.hit(f"{email}|{client}")
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if not user:
        burn_password_check(payload.password)
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="This account is disabled. Contact an administrator.")
    if needs_rehash(user.password_hash):
        # Upgrade hashes from the old shared-salt scheme the first time the user signs in.
        user.password_hash = hash_password(payload.password)
        db.commit()
        db.refresh(user)
    return TokenOut(access_token=create_token(user), user=user)


@router.get("/config")
def auth_config():
    """Lets the sign-in page show or hide the sign-up link."""
    return {"allow_registration": settings.allow_registration}


def _domain_allowed(email: str) -> bool:
    domains = settings.registration_email_domains
    return not domains or email.rsplit("@", 1)[-1] in domains


@router.post("/register", response_model=TokenOut, status_code=201)
def register(payload: RegisterInput, request: Request, db: Session = Depends(get_db)):
    if not settings.allow_registration:
        raise HTTPException(status_code=403, detail="Self-registration is disabled. Ask an administrator for an account.")
    if not _domain_allowed(payload.email):
        raise HTTPException(status_code=403, detail="Use your company email address to register.")
    limits.register_by_client.hit(limits.client_key(request))
    if db.execute(select(User.id).where(User.email == payload.email)).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user = User(name=payload.name, email=payload.email, password_hash=hash_password(payload.password),
                role=Role.REQUESTER, department=payload.department)  # fmt: skip
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists") from None
    db.refresh(user)
    return TokenOut(access_token=create_token(user), user=user)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@router.post("/change-password", response_model=TokenOut)
def change_password(
    payload: ChangePasswordInput, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)
):
    """Change the password and sign out every other session. Returns a fresh token for this one."""
    limits.login_by_account.hit(f"{user.email}|{limits.client_key(request)}")
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    if payload.new_password == payload.current_password:
        raise HTTPException(status_code=400, detail="Choose a password different from the current one")
    user.password_hash = hash_password(payload.new_password)
    revoke_tokens(user)
    db.commit()
    db.refresh(user)
    return TokenOut(access_token=create_token(user), user=user)
