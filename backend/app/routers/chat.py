from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import anthropic

from app.config import settings
from app.db import SessionLocal
from app.models.schema import Video, Transcript, ChatSession, ChatMessage, ChatScope, ChatRole

router = APIRouter()
client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

CHAT_SYSTEM_PROMPT = """You are answering questions about a specific video, using only
the transcript provided below. If the answer isn't in the material, say so
rather than guessing. Cite the approximate timestamp when you can, drawing
only on timestamps present in the transcript.

Note: this is single-video chat (Phase 1 scope, PRD §5 FR5). Cross-library
chat is Phase 2/3, requiring the embeddings/RAG retrieval layer (PRD §12)."""


class ChatRequest(BaseModel):
    video_id: str
    user_id: str
    message: str
    session_id: str | None = None  # omit to start a new session


@router.post("")
def chat(payload: ChatRequest):
    with SessionLocal() as db:
        video = db.get(Video, payload.video_id)
        if video is None:
            raise HTTPException(404, "Video not found.")

        transcript = db.query(Transcript).filter(Transcript.video_id == payload.video_id).first()
        if transcript is None:
            raise HTTPException(409, "Transcript not ready yet -- video is still processing.")

        # Get or create the chat session
        if payload.session_id:
            session = db.get(ChatSession, payload.session_id)
            if session is None:
                raise HTTPException(404, "Chat session not found.")
        else:
            session = ChatSession(
                user_id=payload.user_id,
                scope=ChatScope.single_video,
                video_id=payload.video_id,
            )
            db.add(session)
            db.flush()

        # Pull prior turns for multi-turn context
        prior_messages = (
            db.query(ChatMessage)
            .filter(ChatMessage.session_id == session.id)
            .order_by(ChatMessage.created_at)
            .all()
        )

        anthropic_messages = [
            {"role": m.role.value, "content": m.content} for m in prior_messages
        ]
        anthropic_messages.append({"role": "user", "content": payload.message})

        response = client.messages.create(
            model=settings.chat_model,
            max_tokens=1000,
            system=f"{CHAT_SYSTEM_PROMPT}\n\n---TRANSCRIPT---\n{transcript.raw_text}",
            messages=anthropic_messages,
        )
        answer = response.content[0].text

        db.add(ChatMessage(session_id=session.id, role=ChatRole.user, content=payload.message))
        db.add(ChatMessage(session_id=session.id, role=ChatRole.assistant, content=answer))
        db.commit()

        return {"session_id": session.id, "answer": answer}
