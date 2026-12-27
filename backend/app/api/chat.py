"""Streaming Genie chat API endpoint (SSE)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.agent.genie import stream_genie_chat
from backend.app.core.rate_limit import enforce_rate_limit
from backend.app.core.security import get_current_user
from backend.app.db.models import User
from backend.app.db.postgres import get_db

router = APIRouter(prefix="/api", tags=["chat"])


class ChatMessage(BaseModel):
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str = Field(..., min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    """Confirmation state is strictly server-derived from PostgreSQL, never a client flag."""

    messages: list[ChatMessage] = Field(..., min_length=1, max_length=40)


@router.post("/chat/stream")
def chat_stream(
    req: ChatRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    enforce_rate_limit(request, "chat_stream", max_requests=45, window_seconds=60)
    msgs = [m.model_dump() for m in req.messages]
    return StreamingResponse(
        stream_genie_chat(db=db, user=user, messages=msgs),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
