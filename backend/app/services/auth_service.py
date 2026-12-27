"""Authentication, user profile, and evaluation token service."""

from __future__ import annotations

import secrets
import uuid
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.app.core.normalization import normalize_allergens, normalize_user_diet
from backend.app.core.security import create_access_token, hash_password, verify_password
from backend.app.db.models import User, UserProfile
from backend.app.schemas.auth import (
    EvalTokenRequest,
    LoginRequest,
    ProfileResponse,
    ProfileUpdateRequest,
    SignupRequest,
)


def to_profile_response(user: User) -> ProfileResponse:
    p = user.profile
    return ProfileResponse(
        user_id=user.id,
        name=user.name,
        email=user.email,
        city=p.city,
        address=p.address,
        diet=p.diet,
        allergens=list(p.allergens or []),
        default_budget=float(p.default_budget),
        is_eval_user=user.is_eval_user,
    )


def signup_user(db: Session, req: SignupRequest) -> tuple[User, str]:
    email_norm = req.email.strip().lower()
    existing = db.query(User).filter(User.email == email_norm).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        name=req.name.strip(),
        email=email_norm,
        password_hash=hash_password(req.password),
        is_eval_user=False,
    )
    profile = UserProfile(
        city=req.city.strip(),
        address=req.address.strip(),
        diet=normalize_user_diet(req.diet),
        allergens=normalize_allergens(req.allergens) or [],
        default_budget=Decimal(str(round(req.default_budget, 2))),
    )
    user.profile = profile
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.email, is_eval=False)
    return user, token


def login_user(db: Session, req: LoginRequest) -> tuple[User, str]:
    email_norm = req.email.strip().lower()
    user = db.query(User).filter(User.email == email_norm).first()
    if user is None or not verify_password(req.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = create_access_token(user.id, user.email, is_eval=user.is_eval_user)
    return user, token


def update_profile(db: Session, user: User, req: ProfileUpdateRequest) -> User:
    if req.name is not None:
        user.name = req.name.strip()
    p = user.profile
    if req.city is not None:
        p.city = req.city.strip()
    if req.address is not None:
        p.address = req.address.strip()
    if req.diet is not None:
        p.diet = normalize_user_diet(req.diet)
    if req.allergens is not None:
        p.allergens = normalize_allergens(req.allergens) or []
    if req.default_budget is not None:
        p.default_budget = Decimal(str(round(req.default_budget, 2)))
    db.commit()
    db.refresh(user)
    return user


def create_eval_user(db: Session, req: EvalTokenRequest) -> str:
    """Create a fresh isolated eval user for POST /api/eval/token."""
    unique_id = uuid.uuid4().hex
    email = f"eval-{unique_id}@twiggy.local"
    random_pw = secrets.token_urlsafe(24)

    user = User(
        name=f"Eval User {unique_id[:8]}",
        email=email,
        password_hash=hash_password(random_pw),
        is_eval_user=True,
    )
    user.profile = UserProfile(
        city=req.city.strip(),
        address=f"Default eval address, {req.city.strip()}",
        diet=normalize_user_diet(req.diet),
        allergens=normalize_allergens(req.allergens) or [],
        default_budget=Decimal(str(round(req.budget, 2))),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return create_access_token(user.id, user.email, is_eval=True)
