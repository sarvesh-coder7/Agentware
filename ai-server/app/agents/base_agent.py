"""
Base Agent for Agentware AI Engine.
All specialized agents inherit from this class and use the centralized LLMService.
Individual agents must NEVER create their own API clients.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
import logging

from app.services.llm_service import llm_service, LLMResponse

logger = logging.getLogger("agentware.agents")


class BaseAgent(ABC):
    """Abstract base agent utilizing the centralized LLM client with automatic failover."""

    def __init__(self, name: str, role: str):
        self.name = name
        self.role = role
        # Strictly use centralized LLM service — no separate API clients
        self.llm = llm_service

    @abstractmethod
    def get_system_prompt(self) -> str:
        """Return the specialized agent's system prompt."""
        pass

    async def execute(
        self,
        prompt: str,
        temperature: float = 0.2,
        max_tokens: int = 4096,
        json_mode: bool = False,
    ) -> LLMResponse:
        """Run agent analysis through the centralized fallback pipeline."""
        logger.info(f"Agent [{self.name}] starting execution...")
        response = await self.llm.generate_text(
            prompt=prompt,
            system_prompt=self.get_system_prompt(),
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=json_mode,
        )
        logger.info(f"Agent [{self.name}] completed execution via provider: {response.provider}")
        return response
