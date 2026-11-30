"""DEVFLOW - AI Developer Workflow Platform
FastAPI main application entry point.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.api.analyze import router as analyze_router
from app.api.chat import router as chat_router
from app.api.reports import router as reports_router
from app.api.pdf import router as pdf_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("devflow")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"🚀 {settings.PRODUCT_NAME} backend starting up")
    logger.info(f"   Provider Priority: {' -> '.join(settings.get_provider_priority())}")
    logger.info(f"   Astra API Key:     {'SET ✓' if settings.ASTRA_API_KEY else 'MISSING ✗'}")
    logger.info(f"   Gemini API Key:    {'SET ✓' if settings.GEMINI_API_KEY else 'MISSING ✗'}")
    logger.info(f"   Groq API Key:      {'SET ✓' if settings.GROQ_API_KEY else 'MISSING ✗'}")
    logger.info(f"   GitHub Token:      {'SET ✓' if settings.GITHUB_TOKEN else 'NOT SET (rate limit: 60 req/hr)'}")
    yield
    logger.info(f"👋 {settings.PRODUCT_NAME} backend shutting down")


app = FastAPI(
    title=f"{settings.PRODUCT_NAME} API",
    description="AI Developer Workflow Platform — analyze repositories, understand codebases, generate reports.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow all origins in development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(analyze_router, prefix="/api/analyze", tags=["analyze"])
app.include_router(chat_router, prefix="/api/chat", tags=["chat"])
app.include_router(reports_router, prefix="/api/analyses", tags=["analyses"])
app.include_router(pdf_router, prefix="/api/analyses", tags=["pdf"])


@app.get("/", tags=["root"])
async def root():
    return {
        "status": "ok",
        "product": settings.PRODUCT_NAME,
        "message": "DEVFLOW Backend API is running.",
        "frontend_url": "http://localhost:5173",
        "docs_url": "/docs",
        "health_url": "/api/health"
    }


@app.get("/api/health", tags=["health"])
async def health():
    return {
        "status": "ok",
        "product": settings.PRODUCT_NAME,
        "model": settings.AI_MODEL,
    }


@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    return JSONResponse(status_code=404, content={"detail": "Resource not found"})


@app.exception_handler(500)
async def server_error_handler(request: Request, exc):
    logger.error(f"Internal error: {exc}")
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
