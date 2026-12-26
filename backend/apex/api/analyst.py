import json
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .deps import S

router = APIRouter(prefix="/api/analyst")


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    conversation_id: int | None = None
    asset_id: str | None = Field(None, description="The asset on screen, used when the question names none")


class AISettings(BaseModel):
    enabled: bool
    model: str | None = Field(None, max_length=120)


@router.get("/status")
async def status(s: S, refresh: bool = False) -> dict[str, Any]:
    return await s.ollama.status(refresh)


@router.put("/settings")
async def save(body: AISettings, s: S) -> dict[str, Any]:
    s.db.set_setting("ai_enabled", body.enabled)
    s.db.set_setting("ai_model", body.model or "")
    return await s.ollama.status(refresh=True)


@router.post("/ask")
async def ask(body: Question, s: S) -> StreamingResponse:
    if body.asset_id:
        await s.market.asset(body.asset_id)

    async def lines():
        async for event in s.analyst.ask(body.question, body.conversation_id, body.asset_id):
            yield json.dumps(event) + "\n"
    return StreamingResponse(lines(), media_type="application/x-ndjson", headers={"X-Accel-Buffering": "no"})


@router.get("/conversations")
async def conversations(s: S) -> list[dict[str, Any]]:
    return s.db.query("SELECT c.*, COUNT(m.id) messages FROM conversations c LEFT JOIN messages m ON m.conversation_id=c.id "
                      "GROUP BY c.id ORDER BY c.id DESC LIMIT 100")


@router.get("/conversations/{conversation_id}")
async def conversation(conversation_id: int, s: S) -> dict[str, Any]:
    c = s.db.one("SELECT * FROM conversations WHERE id=?", (conversation_id,))
    if not c:
        raise HTTPException(404, "Conversation not found")
    rows = s.db.query("SELECT id, ts, role, payload FROM messages WHERE conversation_id=? ORDER BY id", (conversation_id,))
    return {**c, "messages": [{**r, "payload": json.loads(r["payload"])} for r in rows]}


@router.delete("/conversations/{conversation_id}")
async def delete(conversation_id: int, s: S) -> dict[str, bool]:
    return {"deleted": bool(s.db.execute("DELETE FROM conversations WHERE id=?", (conversation_id,)))}
