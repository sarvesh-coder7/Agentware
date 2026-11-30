from typing import Dict, List, Optional

from app.core import storage
from app.models.schemas import ChatMessage, ChatResponse
from app.services import ai_service


async def maintain_context(analysis_id: str) -> Optional[Dict]:
    """Retrieve analysis record and recent message history."""
    analysis = await storage.get_analysis(analysis_id)
    if not analysis:
        return None
    messages = await storage.get_messages(analysis_id, limit=20)
    return {
        "analysis": analysis,
        "messages": messages,
    }


def build_system_prompt(analysis: Dict) -> str:
    """Build a system prompt injecting the repository context."""
    report = analysis.get("report") or {}
    project_name = analysis.get("project_name", "Unknown Project")

    if isinstance(report, dict):
        exec_summary = report.get("executive_summary", "")
        ts = report.get("tech_stack", {})
        if isinstance(ts, dict):
            langs = ", ".join(ts.get("languages", []))
            frameworks = ", ".join(ts.get("frameworks", []))
            tech_info = f"Languages: {langs}. Frameworks: {frameworks}."
        else:
            tech_info = ""
    else:
        exec_summary = ""
        tech_info = ""

    prompt = f"""You are DEVFLOW AI, analyzing the project: {project_name}

Summary: {exec_summary}

Tech Stack: {tech_info}

Answer questions about this codebase accurately and concisely."""

    return prompt


def format_response(ai_response: str) -> str:
    """Clean up and format an AI chat response."""
    # Strip excessive whitespace
    response = ai_response.strip()
    # Ensure it doesn't start with unwanted preamble
    for prefix in ["As an AI assistant, ", "Sure! ", "Of course! ", "Certainly! "]:
        if response.startswith(prefix):
            response = response[len(prefix):]
    return response


async def process_chat(
    analysis_id: str,
    message: str,
    history: List[ChatMessage],
) -> ChatResponse:
    """
    Full chat pipeline: get context, call AI, store messages, return response.
    """
    analysis = await storage.get_analysis(analysis_id)
    if not analysis:
        return ChatResponse(
            message="Analysis not found. Please run an analysis first.",
            sources=[],
        )

    # Store user message
    await storage.append_message(analysis_id, "user", message)

    # Get stored messages as extra context
    stored_msgs = await storage.get_messages(analysis_id, limit=20)
    # Merge passed history with stored (prefer passed history as it's fresher)
    combined_history = history if history else [
        ChatMessage(role=m["role"], content=m["content"])
        for m in stored_msgs[:-1]  # Exclude the message we just appended
        if m["role"] in ("user", "assistant")
    ]

    # Call AI
    response = await ai_service.chat(
        message=message,
        analysis_context=analysis,
        history=combined_history,
    )

    # Format response
    response.message = format_response(response.message)

    # Store assistant response
    await storage.append_message(analysis_id, "assistant", response.message)

    return response
