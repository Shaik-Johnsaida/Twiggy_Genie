"""Pydantic schemas for signup, login, profile, and POST /api/eval/token."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from backend.app.core.normalization import normalize_allergens, normalize_user_diet


class SignupRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    city: str = Field(..., min_length=1, max_length=80)
    address: str = Field(default="", max_length=500)
    diet: str = "veg"
    allergens: list[str] = Field(default_factory=list)
    default_budget: float = Field(default=500, gt=0)

    @field_validator("diet")
    @classmethod
    def _val_diet(cls, v: str) -> str:
        return normalize_user_diet(v)

    @field_validator("allergens")
    @classmethod
    def _val_allergens(cls, v: list[str]) -> list[str]:
        result = normalize_allergens(v)
        return result if result is not None else []


class LoginRequest(BaseModel):
    email: str
    password: str


class ProfileUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    city: str | None = Field(default=None, min_length=1, max_length=80)
    address: str | None = Field(default=None, max_length=500)
    diet: str | None = None
    allergens: list[str] | None = None
    default_budget: float | None = Field(default=None, gt=0)

    @field_validator("diet")
    @classmethod
    def _val_diet(cls, v: str | None) -> str | None:
        return normalize_user_diet(v) if v is not None else None

    @field_validator("allergens")
    @classmethod
    def _val_allergens(cls, v: list[str] | None) -> list[str] | None:
        return normalize_allergens(v) if v is not None else None


class ProfileResponse(BaseModel):
    user_id: str
    name: str
    email: str
    city: str
    address: str
    diet: str
    allergens: list[str]
    default_budget: float
    is_eval_user: bool


class TokenResponse(BaseModel):
    token: str
    profile: ProfileResponse | None = None


class EvalTokenRequest(BaseModel):
    """Exact required contract from the Round 2 brief."""

    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(..., min_length=1, max_length=80)
    budget: float = Field(default=500, gt=0)

    @field_validator("allergens")
    @classmethod
    def _val_allergens(cls, v: list[str]) -> list[str]:
        result = normalize_allergens(v)
        return result if result is not None else []


class EvalTokenResponse(BaseModel):
    token: str
