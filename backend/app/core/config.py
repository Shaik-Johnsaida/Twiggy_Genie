"""Application configuration loaded strictly from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[3]
load_dotenv(ROOT_DIR / ".env", override=False)


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def require_jwt_secret() -> str:
    """Refuse to run without an explicit JWT_SECRET configured in env."""
    secret = os.getenv("JWT_SECRET", "").strip()
    if not secret:
        raise RuntimeError(
            "JWT_SECRET environment variable is required and cannot be empty."
        )
    return secret


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: os.getenv("DATABASE_URL", "")
    )
    mongo_url: str = field(
        default_factory=lambda: os.getenv("MONGO_URL", "")
    )
    mongo_db: str = field(
        default_factory=lambda: os.getenv("MONGO_DB", "twiggy")
    )
    jwt_secret: str = field(default_factory=require_jwt_secret)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = field(
        default_factory=lambda: int(os.getenv("JWT_EXPIRE_MINUTES", "1440"))
    )
    confirmation_ttl_minutes: int = field(
        default_factory=lambda: int(os.getenv("CONFIRMATION_TTL_MINUTES", "10"))
    )
    cors_origins: list[str] = field(
        default_factory=lambda: _split_csv(
            os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
        )
    )
    delivery_fee_rupees: int = 30
    high_value_threshold_rupees: int = 2000
    avg_speed_kmh: float = 20.0
    gemini_api_key: str = field(
        default_factory=lambda: os.getenv("GEMINI_API_KEY", "")
    )
    gemini_model: str = field(
        default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
    )


def get_settings() -> Settings:
    return Settings()
