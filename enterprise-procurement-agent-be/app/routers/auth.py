from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import limits
from ..config import settings
from ..database import get_db
from ..models import Role, User
from ..schemas import LoginInput, RegisterInput, TokenOut, UserOut
from ..security import burn_password_check, create_token, current_user, hash_password, needs_rehash, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenOut)
def login(payload: LoginInput, request: Request, db: Session = Depends(get_db)):
    email = payload.email.lower()
    limits.login_by_client.hit(limits.client_key(request))
    limits.login_by_account.hit(email)
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if not user:
        burn_password_check(payload.password)
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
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


@router.post("/register", response_model=TokenOut, status_code=201)
def register(payload: RegisterInput, request: Request, db: Session = Depends(get_db)):
    if not settings.allow_registration:
        raise HTTPException(status_code=403, detail="Self-registration is disabled. Ask an administrator for an account.")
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
