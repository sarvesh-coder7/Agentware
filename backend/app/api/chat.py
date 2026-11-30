"""DEVFLOW — Chat API router"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List

from app.core import storage
from app.services import ai_service

router = APIRouter()


class ChatMsg(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    analysis_id: str
    message: str
    history: List[ChatMsg] = []


@router.post("")
@router.post("/")
async def chat(request: ChatRequest):
    """Send a message in the context of an analysis."""
    analysis = await storage.get_analysis(request.analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")

    if analysis.get("status") not in ("complete",):
        raise HTTPException(status_code=400, detail="Analysis is not complete yet")

    # Build history for AI
    history = [{"role": m.role, "content": m.content} for m in request.history]

    response = await ai_service.chat(
        message=request.message,
        analysis_context=analysis,
        history=history,
    )

    # Persist messages
    await storage.append_message(request.analysis_id, "user", request.message)
    await storage.append_message(request.analysis_id, "assistant", response.message)

    return response.model_dump()


@router.get("/{analysis_id}/messages")
async def get_messages(analysis_id: str):
    """Retrieve all messages for an analysis."""
    analysis = await storage.get_analysis(analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")
    messages = await storage.get_messages(analysis_id)
    return {"messages": messages}
