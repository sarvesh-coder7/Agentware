"""
App configuration — loads from .env file.
Searches for .env in multiple locations so it works regardless of CWD.
"""
from pathlib import Path
from typing import Optional, List
from pydantic_settings import BaseSettings


def _find_env_file() -> str:
    """Find the .env file in project root or backend/."""
    candidates = [
        Path(".env"),
        Path("../.env"),
        Path(__file__).parent.parent.parent / ".env",
        Path(__file__).parent.parent / ".env",
    ]
    for path in candidates:
        if path.exists():
            return str(path.resolve())
    return str(Path(__file__).parent.parent.parent / ".env")


class Settings(BaseSettings):
    # App
    PRODUCT_NAME: str = "DEVFLOW"
    MAX_UPLOAD_MB: int = 50
    MAX_FILE_CONTENT_KB: int = 150

    # Primary Provider: Astra -> Gemini -> Groq
    AI_PRIMARY_PROVIDER: str = "astra"

    # Provider 1: Astra (Experimental Labs)
    ASTRA_API_KEY: str = ""
    ASTRA_BASE_URL: str = "https://api.experientiallabs.ai/v1"
    ASTRA_MODEL: str = "gpt-6-astra"
    ASTRA_MAX_OUTPUT_TOKENS: int = 8192
    ASTRA_MAX_PROMPT_CHARS: int = 60000

    # Provider 2: Google Gemini
    GEMINI_API_KEY: str = ""
    GEMINI_BASE_URL: Optional[str] = None
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_MAX_OUTPUT_TOKENS: int = 8192
    GEMINI_MAX_PROMPT_CHARS: int = 60000

    # Provider 3: Groq (Final Fallback)
    GROQ_API_KEY: str = ""
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    GROQ_MAX_OUTPUT_TOKENS: int = 2048
    GROQ_MAX_PROMPT_CHARS: int = 16000

    # Legacy aliases for backward compatibility
    AI_MODEL: str = "openai/gpt-oss-120b"
    AI_BASE_URL: str = "https://api.groq.com/openai/v1"

    # AI Server connection URL (if running standalone)
    AI_SERVER_URL: str = "http://localhost:8001"

    # GitHub — set for higher rate limits (5000 req/hr vs 60 req/hr)
    GITHUB_TOKEN: Optional[str] = None
    GITHUB_CLIENT_ID: Optional[str] = None
    GITHUB_CLIENT_SECRET: Optional[str] = None

    # Supabase (optional)
    SUPABASE_URL: Optional[str] = None
    SUPABASE_ANON_KEY: Optional[str] = None
    SUPABASE_SERVICE_ROLE_KEY: Optional[str] = None

    ENABLE_CODE_EXECUTION: bool = False

    model_config = {
        "env_file": _find_env_file(),
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    def get_provider_priority(self) -> List[str]:
        providers = ["astra", "gemini", "groq"]
        primary = (self.AI_PRIMARY_PROVIDER or "astra").lower().strip()
        if primary in providers:
            remaining = [p for p in providers if p != primary]
            return [primary] + remaining
        return providers


settings = Settings()
