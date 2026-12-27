"""FastAPI entrypoint for Twiggy Commerce API."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from backend.app.api import auth, commerce
from backend.app.core.config import get_settings
from backend.app.db.mongo import get_catalogue_repo
from backend.app.db.postgres import create_tables, get_engine
from backend.app.mcp.server import create_mcp_asgi_app, mcp as mcp_server


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    if settings.database_url:
        create_tables()
    async with mcp_server.session_manager.run():
        yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Twiggy Commerce API",
        version="0.2.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(auth.router)
    app.include_router(commerce.router)
    app.mount("/mcp", create_mcp_asgi_app())

    @app.get("/health")
    def health() -> dict:
        pg_ok = False
        mongo_ok = False
        try:
            with get_engine().connect() as conn:
                conn.execute(text("SELECT 1"))
            pg_ok = True
        except Exception:
            pg_ok = False
        try:
            mongo_ok = get_catalogue_repo().ping()
        except Exception:
            mongo_ok = False
        return {
            "status": "ok" if (pg_ok and mongo_ok) else "degraded",
            "databases": {
                "postgres": "up" if pg_ok else "down",
                "mongodb": "up" if mongo_ok else "down",
            },
        }

    return app


app = create_app()
