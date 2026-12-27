"""PostgreSQL SQLAlchemy engine and session management.

Handles Neon connection strings (`postgres://`, `postgresql://`) automatically.
Prefers `psycopg` v3 (native on Linux/Render). Falls back to pure-Python `pg8000`
automatically if `psycopg`'s native DLL is blocked (e.g., Windows Application Control).
"""

from __future__ import annotations

import ssl
from collections.abc import Generator
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.app.core.config import get_settings


class Base(DeclarativeBase):
    pass


_engine = None
_SessionLocal = None


def _psycopg_available() -> bool:
    try:
        import psycopg  # noqa: F401

        return True
    except Exception:
        return False


def normalize_database_url(url: str) -> str:
    """Normalize Postgres URLs (including Neon postgres:// and postgresql://) for psycopg v3."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


def _to_pg8000_url_and_args(url: str) -> tuple[str, dict]:
    """Convert a Postgres URL to postgresql+pg8000:// and translate sslmode to ssl_context."""
    cleaned = url.strip()
    if cleaned.startswith("postgresql+psycopg://"):
        cleaned = "postgresql+pg8000://" + cleaned[len("postgresql+psycopg://") :]
    elif cleaned.startswith("postgresql://"):
        cleaned = "postgresql+pg8000://" + cleaned[len("postgresql://") :]
    elif cleaned.startswith("postgres://"):
        cleaned = "postgresql+pg8000://" + cleaned[len("postgres://") :]

    parsed = urlsplit(cleaned)
    params = parse_qsl(parsed.query, keep_blank_values=True)
    sslmode = ""
    kept = []
    for k, v in params:
        lk = k.lower()
        if lk == "sslmode":
            sslmode = v.lower()
        elif lk == "channel_binding":
            # pg8000 does not accept channel_binding in URL query params.
            continue
        else:
            kept.append((k, v))

    new_url = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(kept), parsed.fragment))
    connect_args: dict = {}
    if sslmode and sslmode != "disable":
        connect_args["ssl_context"] = ssl.create_default_context()
    return new_url, connect_args


def init_engine(database_url: str | None = None):
    global _engine, _SessionLocal
    raw_url = database_url or get_settings().database_url
    if not raw_url:
        raise RuntimeError("DATABASE_URL is not configured in environment variables.")

    if raw_url.startswith("sqlite"):
        url = raw_url
        connect_args: dict = {"check_same_thread": False}
    elif _psycopg_available():
        url = normalize_database_url(raw_url)
        connect_args = {}
    else:
        url, connect_args = _to_pg8000_url_and_args(raw_url)

    _engine = create_engine(url, pool_pre_ping=True, connect_args=connect_args)
    _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False)
    return _engine


def get_engine():
    if _engine is None:
        return init_engine()
    return _engine


def create_tables() -> None:
    from sqlalchemy import text

    from backend.app.db import models  # noqa: F401

    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    # Safe additive migration for existing PostgreSQL deployments (Neon/Render).
    if engine.dialect.name == "postgresql":
        stmts = (
            "ALTER TABLE order_confirmations ADD COLUMN IF NOT EXISTS requires_budget_confirm BOOLEAN NOT NULL DEFAULT FALSE",
            "ALTER TABLE order_confirmations ADD COLUMN IF NOT EXISTS budget_confirm_acked_at TIMESTAMPTZ NULL",
            "ALTER TABLE order_confirmations ADD COLUMN IF NOT EXISTS high_value_confirm_acked_at TIMESTAMPTZ NULL",
        )
        with engine.begin() as conn:
            for s in stmts:
                conn.execute(text(s))


def get_db() -> Generator[Session, None, None]:
    if _SessionLocal is None:
        init_engine()
    assert _SessionLocal is not None
    db = _SessionLocal()
    try:
        yield db
    finally:
        db.close()
