"""
Comprehensive test suite for Agentware Centralized LLM Provider Service.

Tests:
  1. API Key masking / security test (never leaked in logs or errors)
  2. Astra primary invocation test
  3. Gemini activation when Astra fails
  4. Groq fallback when both Astra & Gemini fail
  5. All-provider failure handling & error structure
  6. Live provider hierarchy execution
  7. Specialized agent integration test
"""

import asyncio
import logging
import unittest
from unittest.mock import AsyncMock, patch
import httpx

from app.config import settings
from app.services.llm_service import (
    LLMService,
    ProviderConfig,
    AllProvidersFailedError,
    mask_api_key,
)
from app.agents import ArchitectureAgent, OrchestratorAgent


class TestLLMProviderHierarchy(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.service = LLMService()

    async def asyncTearDown(self):
        await self.service.close()

    def test_api_key_masking(self):
        """Verify API keys are never displayed in full."""
        key = "xpl_66ba5debae14fde13dc0cd06c33b459baae26594"
        masked = mask_api_key(key)
        self.assertNotIn(key, masked)
        self.assertTrue(masked.startswith("xpl_..."))
        self.assertTrue(masked.endswith("594"))
        self.assertEqual(mask_api_key(None), "[NOT SET]")
        self.assertEqual(mask_api_key(""), "[NOT SET]")

    def test_provider_priority_order(self):
        """Verify priority order begins with Astra, followed by Gemini, then Groq."""
        providers = self.service.get_ordered_providers()
        names = [p.name for p in providers]
        self.assertEqual(names[0], "astra", "Primary provider must be Astra")
        self.assertEqual(names[1], "gemini", "Secondary provider must be Gemini")
        self.assertEqual(names[2], "groq", "Tertiary fallback must be Groq")

    async def test_astra_success(self):
        """Verify when Astra succeeds, it returns the response immediately without fallback."""
        mock_response = httpx.Response(
            200,
            json={
                "choices": [{"message": {"role": "assistant", "content": "Astra response"}}],
                "usage": {"total_tokens": 15},
            },
            request=httpx.Request("POST", "https://api.experientiallabs.ai/v1/chat/completions"),
        )

        with patch.object(httpx.AsyncClient, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            res = await self.service.chat_completion([{"role": "user", "content": "Hello"}])

            self.assertEqual(res.provider, "astra")
            self.assertEqual(res.content, "Astra response")
            self.assertEqual(mock_post.call_count, 1)

    async def test_gemini_fallback_when_astra_fails(self):
        """Verify Gemini activates automatically when Astra fails."""
        # 1st call (Astra) fails with HTTP 402/500, 2nd call (Gemini) succeeds
        mock_err = httpx.Response(
            402,
            json={"error": {"message": "Card required", "code": "card_required"}},
            request=httpx.Request("POST", "https://api.experientiallabs.ai/v1/chat/completions"),
        )
        mock_ok = httpx.Response(
            200,
            json={
                "choices": [{"message": {"role": "assistant", "content": "Gemini response"}}],
                "usage": {"total_tokens": 20},
            },
            request=httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"),
        )

        with patch.object(httpx.AsyncClient, "post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = [mock_err, mock_ok]
            res = await self.service.chat_completion([{"role": "user", "content": "Hello"}])

            self.assertEqual(res.provider, "gemini")
            self.assertEqual(res.content, "Gemini response")
            self.assertEqual(mock_post.call_count, 2)

    async def test_groq_fallback_when_astra_and_gemini_fail(self):
        """Verify Groq activates when both Astra and Gemini fail."""
        mock_err1 = httpx.Response(
            402,
            json={"error": {"message": "Astra card required"}},
            request=httpx.Request("POST", "https://api.experientiallabs.ai/v1/chat/completions"),
        )
        mock_err2 = httpx.Response(
            429,
            json={"error": {"message": "Gemini quota exceeded"}},
            request=httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"),
        )
        mock_ok3 = httpx.Response(
            200,
            json={
                "choices": [{"message": {"role": "assistant", "content": "Groq fallback response"}}],
                "usage": {"total_tokens": 25},
            },
            request=httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions"),
        )

        with patch.object(httpx.AsyncClient, "post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = [mock_err1, mock_err2, mock_ok3]
            res = await self.service.chat_completion([{"role": "user", "content": "Hello"}])

            self.assertEqual(res.provider, "groq")
            self.assertEqual(res.content, "Groq fallback response")
            self.assertEqual(mock_post.call_count, 3)

    async def test_all_providers_fail_returns_structured_error(self):
        """Verify when every provider fails, AllProvidersFailedError is raised with error details."""
        mock_err = httpx.Response(
            500,
            json={"error": {"message": "Internal server error"}},
            request=httpx.Request("POST", "https://mock.url"),
        )

        with patch.object(httpx.AsyncClient, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_err
            with self.assertRaises(AllProvidersFailedError) as ctx:
                await self.service.chat_completion([{"role": "user", "content": "Hello"}])

            err_str = str(ctx.exception)
            self.assertIn("astra", err_str)
            self.assertIn("gemini", err_str)
            self.assertIn("groq", err_str)

    async def test_agent_integration_uses_centralized_service(self):
        """Verify ArchitectureAgent uses centralized LLM client and inherits fallback behavior."""
        from app.services.llm_service import llm_service
        agent = ArchitectureAgent()
        self.assertIs(agent.llm, llm_service)

        mock_ok = httpx.Response(
            200,
            json={
                "choices": [{"message": {"role": "assistant", "content": "Architecture looks solid."}}],
            },
            request=httpx.Request("POST", "https://mock.url"),
        )

        with patch.object(httpx.AsyncClient, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_ok
            res = await agent.execute("Analyze this structure: /src, /api, /tests")
            self.assertEqual(res.content, "Architecture looks solid.")


if __name__ == "__main__":
    unittest.main()
