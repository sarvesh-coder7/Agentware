import logging
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.config import settings
from app.services.llm_service import (
    llm_service,
    AllProvidersFailedError,
    mask_api_key,
)
from app.agents import OrchestratorAgent
from app.api.analyze import router as analyze_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("agentware.server")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"🚀 {settings.PRODUCT_NAME} AI Server starting on port {settings.AI_SERVER_PORT}")
    priority = settings.get_provider_priority()
    logger.info(f"   Provider Priority: {' -> '.join(priority)}")
    logger.info(f"   Astra API Key:     {mask_api_key(settings.ASTRA_API_KEY)}")
    logger.info(f"   Gemini API Key:    {mask_api_key(settings.GEMINI_API_KEY)}")
    logger.info(f"   Groq API Key:      {mask_api_key(settings.GROQ_API_KEY)}")
    yield
    await llm_service.close()
    logger.info(f"👋 {settings.PRODUCT_NAME} AI Server shutting down")


app = FastAPI(
    title="Agentware AI Engine",
    description="Multi-agent AI-powered repository analysis engine with Astra -> Gemini -> Groq fallback",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Repository Analysis & Workspace Routes
app.include_router(analyze_router, prefix="/api", tags=["analyze"])
app.include_router(analyze_router, prefix="/api/analyze", tags=["analyze-direct"])


# ==============================================================================
# Request/Response Schemas
# ==============================================================================

class MessageItem(BaseModel):
    role: str
    content: str


class ChatCompletionRequest(BaseModel):
    messages: List[MessageItem]
    temperature: float = 0.2
    max_tokens: int = 4096
    json_mode: bool = False


class GenerateRequest(BaseModel):
    prompt: str
    system_prompt: Optional[str] = None
    temperature: float = 0.2
    max_tokens: int = 4096
    json_mode: bool = False


class AgentAnalyzeRequest(BaseModel):
    code_summary: str
    agent_type: str = "orchestrator"  # orchestrator, architecture, security, etc.


# ==============================================================================
# Routes
# ==============================================================================

@app.get("/")
async def root():
    return {
        "service": "Agentware AI Server",
        "status": "online",
        "priority": settings.get_provider_priority(),
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "AI Server",
        "provider_status": llm_service.get_provider_status(),
    }


@app.get("/api/providers")
async def get_providers():
    """Inspect active AI provider configuration and priority."""
    return llm_service.get_provider_status()


@app.post("/api/chat/completions")
async def chat_completions(req: ChatCompletionRequest):
    """Chat completions with automatic Astra -> Gemini -> Groq failover."""
    try:
        messages = [{"role": m.role, "content": m.content} for m in req.messages]
        res = await llm_service.chat_completion(
            messages=messages,
            temperature=req.temperature,
            max_tokens=req.max_tokens,
            json_mode=req.json_mode,
        )
        return {
            "content": res.content,
            "provider": res.provider,
            "model": res.model,
            "tokens_used": res.tokens_used,
            "finish_reason": res.finish_reason,
        }
    except AllProvidersFailedError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"LLM execution error: {str(e)}")


@app.post("/api/generate")
async def generate(req: GenerateRequest):
    """Single prompt generation with automatic failover."""
    try:
        res = await llm_service.generate_text(
            prompt=req.prompt,
            system_prompt=req.system_prompt,
            temperature=req.temperature,
            max_tokens=req.max_tokens,
            json_mode=req.json_mode,
        )
        return {
            "content": res.content,
            "provider": res.provider,
            "model": res.model,
            "tokens_used": res.tokens_used,
        }
    except AllProvidersFailedError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation error: {str(e)}")


@app.post("/api/agents/analyze")
async def analyze_with_agent(req: AgentAnalyzeRequest):
    """Execute analysis via Orchestrator or specialized agents."""
    try:
        orchestrator = OrchestratorAgent()
        res = await orchestrator.execute(req.code_summary)
        return {
            "agent": "Orchestrator",
            "report": res.content,
            "provider_used": res.provider,
            "model_used": res.model,
        }
    except AllProvidersFailedError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Agent analysis error: {str(e)}")
