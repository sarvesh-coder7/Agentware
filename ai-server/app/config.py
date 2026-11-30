"""
Configuration module for Agentware AI Server.
Loads environment variables securely with pydantic-settings.
"""
from pathlib import Path
from typing import Optional, List
from pydantic_settings import BaseSettings


def _find_env_file() -> str:
    """Find .env file in ai-server or project root."""
    candidates = [
        Path(".env"),
        Path(__file__).parent.parent / ".env",
        Path(__file__).parent.parent.parent / ".env",
    ]
    for path in candidates:
        if path.exists():
            return str(path.resolve())
    return str(Path(__file__).parent.parent / ".env")


class Settings(BaseSettings):
    # App Settings
    PRODUCT_NAME: str = "Agentware"
    AI_SERVER_PORT: int = 8001
    HOST: str = "0.0.0.0"

    # Primary Provider Selection (priority order starts with this)
    AI_PRIMARY_PROVIDER: str = "astra"

    # Provider 1: Astra (Experimental Labs)
    ASTRA_API_KEY: str = ""
    ASTRA_BASE_URL: str = "https://api.experientiallabs.ai/v1"
    ASTRA_MODEL: str = "gpt-6-astra"

    # Provider 2: Google Gemini
    GEMINI_API_KEY: str = ""
    GEMINI_BASE_URL: Optional[str] = None
    GEMINI_MODEL: str = "gemini-2.5-flash"

    # Provider 3: Groq (Final Fallback)
    GROQ_API_KEY: str = ""
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    GROQ_MODEL: str = "llama-3.3-70b-versatile"

    # Timeouts & Retries
    REQUEST_TIMEOUT_SECONDS: float = 60.0
    MAX_PROVIDER_RETRIES: int = 1

    model_config = {
        "env_file": _find_env_file(),
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    def get_provider_priority(self) -> List[str]:
        """Return provider names in priority order."""
        providers = ["astra", "gemini", "groq"]
        primary = (self.AI_PRIMARY_PROVIDER or "astra").lower().strip()
        if primary in providers:
            # Place primary first, keep remainder in standard fallback order
            remaining = [p for p in providers if p != primary]
            return [primary] + remaining
        return providers


settings = Settings()
