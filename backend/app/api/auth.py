"""Authentication, profile, and mandatory evaluation token endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from backend.app.core.rate_limit import enforce_rate_limit
from backend.app.core.security import get_current_user
from backend.app.db.models import User
from backend.app.db.postgres import get_db
from backend.app.schemas.auth import (
    EvalTokenRequest,
    EvalTokenResponse,
    LoginRequest,
    ProfileResponse,
    ProfileUpdateRequest,
    SignupRequest,
    TokenResponse,
)
from backend.app.services.auth_service import (
    create_eval_user,
    login_user,
    signup_user,
    to_profile_response,
    update_profile,
)

router = APIRouter(prefix="/api", tags=["auth"])


@router.post("/auth/signup", response_model=TokenResponse, status_code=201)
def signup(req: SignupRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    enforce_rate_limit(request, "signup", max_requests=20, window_seconds=60)
    user, token = signup_user(db, req)
    return TokenResponse(token=token, profile=to_profile_response(user))


@router.post("/auth/login", response_model=TokenResponse)
def login(req: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    enforce_rate_limit(request, "login", max_requests=20, window_seconds=60)
    user, token = login_user(db, req)
    return TokenResponse(token=token, profile=to_profile_response(user))


@router.get("/profile", response_model=ProfileResponse)
def read_profile(user: User = Depends(get_current_user)) -> ProfileResponse:
    return to_profile_response(user)


@router.put("/profile", response_model=ProfileResponse)
def write_profile(
    req: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    updated = update_profile(db, user, req)
    return to_profile_response(updated)


@router.post("/eval/token", response_model=EvalTokenResponse)
def eval_token(req: EvalTokenRequest, request: Request, db: Session = Depends(get_db)) -> EvalTokenResponse:
    """Mandatory Round 2 contract: create isolated eval user and return bearer token."""
    enforce_rate_limit(request, "eval_token", max_requests=60, window_seconds=60)
    token = create_eval_user(db, req)
    return EvalTokenResponse(token=token)
