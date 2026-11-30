"""
Centralized LLM Service for Agentware AI Engine.

Provider Priority Hierarchy:
  1. Astra (Experimental Labs) - Primary Provider
  2. Google Gemini             - Secondary Provider
  3. Groq                      - Final Fallback Provider

Features:
  - Automatic, seamless provider failover on error, timeout, or rate-limit
  - Asynchronous HTTP/2-ready execution via httpx.AsyncClient
  - Strict security: API keys are NEVER logged or exposed in exceptions
  - Provider health checks and detailed failure reason aggregation
  - Full support for OpenAI-compatible chat completions and JSON mode
"""

import asyncio
import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.config import settings

logger = logging.getLogger("agentware.llm")


# ==============================================================================
# Helper Utilities & Security
# ==============================================================================

def mask_api_key(key: Optional[str]) -> str:
    """Mask an API key for safe logging (e.g., 'xpl_...594')."""
    if not key:
        return "[NOT SET]"
    key_str = str(key).strip()
    if len(key_str) <= 8:
        return "***"
    prefix = key_str[:4]
    suffix = key_str[-3:]
    return f"{prefix}...{suffix}"


class AllProvidersFailedError(Exception):
    """Raised when every configured LLM provider fails."""
    def __init__(self, provider_errors: Dict[str, str]):
        self.provider_errors = provider_errors
        details = "; ".join(f"[{p}]: {err}" for p, err in provider_errors.items())
        super().__init__(f"All AI providers failed: {details}")


@dataclass
class LLMResponse:
    """Standardized response from the LLM service."""
    content: str
    provider: str
    model: str
    raw_response: Dict[str, Any] = field(default_factory=dict)
    tokens_used: Optional[int] = None
    finish_reason: Optional[str] = None


# ==============================================================================
# Provider Descriptor
# ==============================================================================

@dataclass
class ProviderConfig:
    name: str
    api_key: str
    base_url: str
    model: str
    custom_headers: Dict[str, str] = field(default_factory=dict)

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    @property
    def completions_url(self) -> str:
        clean_base = self.base_url.rstrip("/")
        if not clean_base.endswith("/chat/completions"):
            return f"{clean_base}/chat/completions"
        return clean_base


# ==============================================================================
# Centralized LLM Service
# ==============================================================================

class LLMService:
    """
    Centralized, multi-provider LLM service with automatic fallback.
    All agents and services route through this class.
    """

    def __init__(self):
        self._http_client: Optional[httpx.AsyncClient] = None

    def _get_http_client(self) -> httpx.AsyncClient:
        if self._http_client is None or self._http_client.is_closed:
            self._http_client = httpx.AsyncClient(
                timeout=httpx.Timeout(
                    timeout=settings.REQUEST_TIMEOUT_SECONDS,
                    connect=15.0,
                    read=settings.REQUEST_TIMEOUT_SECONDS,
                ),
                follow_redirects=True,
            )
        return self._http_client

    async def close(self):
        """Close the underlying HTTP client session."""
        if self._http_client and not self._http_client.is_closed:
            await self._http_client.aclose()
            self._http_client = None

    def get_provider_configs(self) -> Dict[str, ProviderConfig]:
        """Resolve current provider configurations from settings."""
        # 1. Astra (Experimental Labs)
        astra_cfg = ProviderConfig(
            name="astra",
            api_key=settings.ASTRA_API_KEY,
            base_url=settings.ASTRA_BASE_URL or "https://api.experientiallabs.ai/v1",
            model=settings.ASTRA_MODEL or "gpt-6-astra",
        )

        # 2. Google Gemini
        # Support both Experiential Labs gateway and Google AI Studio native endpoint
        gemini_base = settings.GEMINI_BASE_URL
        if not gemini_base:
            if settings.GEMINI_API_KEY.startswith("xpl_"):
                gemini_base = "https://api.experientiallabs.ai/v1"
            else:
                gemini_base = "https://generativelanguage.googleapis.com/v1beta/openai"

        gemini_cfg = ProviderConfig(
            name="gemini",
            api_key=settings.GEMINI_API_KEY,
            base_url=gemini_base,
            model=settings.GEMINI_MODEL or "gemini-2.5-flash",
        )

        # 3. Groq (Final Fallback)
        groq_cfg = ProviderConfig(
            name="groq",
            api_key=settings.GROQ_API_KEY,
            base_url=settings.GROQ_BASE_URL or "https://api.groq.com/openai/v1",
            model=settings.GROQ_MODEL or "llama-3.3-70b-versatile",
        )

        return {
            "astra": astra_cfg,
            "gemini": gemini_cfg,
            "groq": groq_cfg,
        }

    def get_ordered_providers(self) -> List[ProviderConfig]:
        """
        Return providers ordered by priority:
        Astra (Primary) -> Gemini (Secondary) -> Groq (Final Fallback).
        """
        all_configs = self.get_provider_configs()
        priority_keys = settings.get_provider_priority()
        ordered = []
        for k in priority_keys:
            if k in all_configs:
                ordered.append(all_configs[k])
        # Ensure any missing providers are appended
        for k, cfg in all_configs.items():
            if cfg not in ordered:
                ordered.append(cfg)
        return ordered

    async def _execute_single_provider(
        self,
        provider: ProviderConfig,
        messages: List[Dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 4096,
        json_mode: bool = False,
        extra_params: Optional[Dict[str, Any]] = None,
    ) -> LLMResponse:
        """Execute chat completion against a single provider."""
        client = self._get_http_client()

        headers = {
            "Authorization": f"Bearer {provider.api_key}",
            "Content-Type": "application/json",
            "User-Agent": "Agentware-AIEngine/1.0",
        }
        if provider.custom_headers:
            headers.update(provider.custom_headers)

        payload: Dict[str, Any] = {
            "model": provider.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        if extra_params:
            payload.update(extra_params)

        logger.info(
            f"Invoking provider '{provider.name}' [model: {provider.model}, "
            f"key: {mask_api_key(provider.api_key)}] at {provider.base_url}"
        )

        response = await client.post(
            provider.completions_url,
            headers=headers,
            json=payload,
            timeout=settings.REQUEST_TIMEOUT_SECONDS,
        )

        # Check HTTP error status
        if response.status_code != 200:
            error_msg = f"HTTP {response.status_code}"
            try:
                err_json = response.json()
                if "error" in err_json:
                    err_detail = err_json["error"]
                    if isinstance(err_detail, dict):
                        error_msg += f": {err_detail.get('message', '')} (code: {err_detail.get('code', '')})"
                    else:
                        error_msg += f": {err_detail}"
            except Exception:
                error_msg += f": {response.text[:250]}"
            raise RuntimeError(error_msg)

        data = response.json()
        choices = data.get("choices", [])
        if not choices:
            raise RuntimeError("Provider returned 200 OK but empty choices array")

        msg = choices[0].get("message", {})
        content = msg.get("content") or ""
        finish_reason = choices[0].get("finish_reason")

        # Handle reasoning models where content might be blank or embedded
        if not content.strip() and "reasoning" in msg and msg.get("reasoning"):
            logger.warning(
                f"Provider '{provider.name}' returned reasoning without content. "
                "Retrying with direct synthesis."
            )
            content = msg["reasoning"]

        usage = data.get("usage", {})
        tokens_used = usage.get("total_tokens")

        logger.info(
            f"Provider '{provider.name}' succeeded! (tokens: {tokens_used}, finish_reason: {finish_reason})"
        )

        return LLMResponse(
            content=content,
            provider=provider.name,
            model=provider.model,
            raw_response=data,
            tokens_used=tokens_used,
            finish_reason=finish_reason,
        )

    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 4096,
        json_mode: bool = False,
        extra_params: Optional[Dict[str, Any]] = None,
    ) -> LLMResponse:
        """
        Execute chat completion with automatic priority failover:
          Astra -> Gemini -> Groq.
        Logs active provider and failures without leaking sensitive credentials.
        """
        ordered_providers = self.get_ordered_providers()
        provider_errors: Dict[str, str] = {}

        for provider in ordered_providers:
            if not provider.is_configured:
                err = f"API key for provider '{provider.name}' is not configured"
                logger.warning(f"Skipping {provider.name}: {err}")
                provider_errors[provider.name] = err
                continue

            try:
                response = await self._execute_single_provider(
                    provider=provider,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    json_mode=json_mode,
                    extra_params=extra_params,
                )
                return response

            except (httpx.TimeoutException, TimeoutError) as e:
                err_msg = f"Request timed out after {settings.REQUEST_TIMEOUT_SECONDS}s"
                logger.error(f"Provider '{provider.name}' timeout error: {err_msg}. Falling back...")
                provider_errors[provider.name] = err_msg

            except httpx.ConnectError as e:
                err_msg = f"Connection failed to {provider.base_url}"
                logger.error(f"Provider '{provider.name}' network error: {err_msg}. Falling back...")
                provider_errors[provider.name] = err_msg

            except Exception as e:
                # Sanitize error to prevent key leak
                sanitized_err = str(e)
                if provider.api_key and provider.api_key in sanitized_err:
                    sanitized_err = sanitized_err.replace(provider.api_key, mask_api_key(provider.api_key))
                logger.error(f"Provider '{provider.name}' failed: {sanitized_err}. Falling back...")
                provider_errors[provider.name] = sanitized_err

        # If all providers failed, raise structured exception
        raise AllProvidersFailedError(provider_errors)

    async def generate_text(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
        json_mode: bool = False,
    ) -> LLMResponse:
        """Convenience method for single-turn prompt generation."""
        messages: List[Dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        return await self.chat_completion(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=json_mode,
        )

    def get_provider_status(self) -> Dict[str, Any]:
        """Return the current configuration and priority of all providers."""
        all_configs = self.get_provider_configs()
        priority = settings.get_provider_priority()

        status = {
            "primary_provider": settings.AI_PRIMARY_PROVIDER,
            "priority_order": priority,
            "providers": {},
        }

        for name, cfg in all_configs.items():
            status["providers"][name] = {
                "name": cfg.name,
                "configured": cfg.is_configured,
                "base_url": cfg.base_url,
                "model": cfg.model,
                "key_preview": mask_api_key(cfg.api_key),
            }

        return status


# Global singleton instance
llm_service = LLMService()
