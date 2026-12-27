"""Streaming Genie chat API endpoint (SSE)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.agent.genie import stream_genie_chat
from backend.app.core.security import get_current_user
from backend.app.db.models import User
from backend.app.db.postgres import get_db

router = APIRouter(prefix="/api", tags=["chat"])


class ChatMessage(BaseModel):
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str = Field(..., min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(..., min_length=1, max_length=40)
    high_value_confirmed_turn: bool = False


@router.post("/chat/stream")
def chat_stream(
    req: ChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    msgs = [m.model_dump() for m in req.messages]
    return StreamingResponse(
        stream_genie_chat(
            db=db,
            user=user,
            messages=msgs,
            high_value_confirmed_turn=req.high_value_confirmed_turn,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
