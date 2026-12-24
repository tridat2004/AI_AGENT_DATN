import asyncio
import time
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from google.genai.errors import APIError
from pydantic import BaseModel

from app.core.gemini_client import generate_structured_response, gemini_client
from app.core.gemini_errors import GeminiOutputError, handle_gemini_errors


class ExampleResponse(BaseModel):
    answer: str


class GeminiClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_structured_response_uses_pydantic_schema(self):
        expected = ExampleResponse(answer="ok")
        generate = AsyncMock(
            return_value=SimpleNamespace(parsed=expected, usage_metadata=None),
        )
        with patch.object(gemini_client.aio.models, "generate_content", generate):
            result = await generate_structured_response(
                operation="test",
                system_instruction="Follow the schema.",
                user_content='{"input":"test"}',
                response_model=ExampleResponse,
                max_output_tokens=40,
            )

        self.assertEqual(result, expected)
        config = generate.call_args.kwargs["config"]
        self.assertEqual(config.response_mime_type, "application/json")
        self.assertIs(config.response_schema, ExampleResponse)
        self.assertEqual(config.max_output_tokens, 40)

    async def test_missing_structured_output_is_rejected(self):
        generate = AsyncMock(
            return_value=SimpleNamespace(parsed=None, usage_metadata=None),
        )
        with patch.object(gemini_client.aio.models, "generate_content", generate):
            with self.assertRaises(GeminiOutputError):
                await generate_structured_response(
                    operation="test",
                    system_instruction="Follow the schema.",
                    user_content="test",
                    response_model=ExampleResponse,
                    max_output_tokens=40,
                )

    async def test_rate_limit_error_is_mapped_to_http_429(self):
        api_error = APIError(
            code=429,
            response_json={"error": {"message": "quota exhausted"}},
        )

        async def raise_api_error():
            raise api_error

        with self.assertRaises(HTTPException) as raised:
            await handle_gemini_errors(raise_api_error)()
        self.assertEqual(raised.exception.status_code, 429)


class GeminiRetryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        # One model only, whatever the developer's .env says.
        fallbacks = patch("app.core.gemini_client.settings.gemini_fallback_models", "")
        fallbacks.start()
        self.addCleanup(fallbacks.stop)

    """One-shot calls retry brief overloads so a user waiting on the UI does not see them."""

    def _call(self, generate):
        return generate_structured_response(
            operation="test", system_instruction="s", user_content="u",
            response_model=ExampleResponse, max_output_tokens=40,
        )

    async def test_retries_overload_then_succeeds(self):
        ok = SimpleNamespace(parsed=ExampleResponse(answer="ok"), usage_metadata=None)
        generate = AsyncMock(side_effect=[APIError(503, {"error": {"message": "high demand"}}), APIError(429, {"error": {"message": "rate"}}), ok])
        with patch.object(gemini_client.aio.models, "generate_content", generate), \
             patch("app.core.gemini_client.settings.llm_retry_backoff_seconds", 0):
            result = await self._call(generate)
        self.assertEqual(result.answer, "ok")
        self.assertEqual(generate.await_count, 3)

    async def test_gives_up_after_the_retry_budget(self):
        generate = AsyncMock(side_effect=APIError(503, {"error": {"message": "high demand"}}))
        with patch.object(gemini_client.aio.models, "generate_content", generate), \
             patch("app.core.gemini_client.settings.llm_retry_backoff_seconds", 0):
            with self.assertRaises(APIError):
                await self._call(generate)
        self.assertEqual(generate.await_count, 3)

    async def test_client_errors_are_not_retried(self):
        generate = AsyncMock(side_effect=APIError(400, {"error": {"message": "bad request"}}))
        with patch.object(gemini_client.aio.models, "generate_content", generate), \
             patch("app.core.gemini_client.settings.llm_retry_backoff_seconds", 0):
            with self.assertRaises(APIError):
                await self._call(generate)
        self.assertEqual(generate.await_count, 1)

    async def test_total_time_is_capped_across_retries(self):
        async def slow_overload(**_):
            await asyncio.sleep(0.15)
            raise APIError(503, {"error": {"message": "high demand"}})

        generate = AsyncMock(side_effect=slow_overload)
        started = time.monotonic()
        with patch.object(gemini_client.aio.models, "generate_content", generate), \
             patch("app.core.gemini_client.settings.llm_retries", 20), \
             patch("app.core.gemini_client.settings.llm_retry_backoff_seconds", 0), \
             patch("app.core.gemini_client.settings.llm_total_timeout_seconds", 0.4):
            with self.assertRaises((APIError, asyncio.TimeoutError)):
                await self._call(generate)
        self.assertLess(time.monotonic() - started, 1.0)

    async def test_does_not_sleep_past_the_total_budget(self):
        generate = AsyncMock(side_effect=APIError(503, {"error": {"message": "high demand"}}))
        with patch.object(gemini_client.aio.models, "generate_content", generate), \
             patch("app.core.gemini_client.settings.llm_retry_backoff_seconds", 5), \
             patch("app.core.gemini_client.settings.llm_total_timeout_seconds", 1):
            with self.assertRaises(APIError):
                await self._call(generate)
        self.assertEqual(generate.await_count, 1)

class GeminiFallbackTests(unittest.IsolatedAsyncioTestCase):
    """GEMINI_FALLBACK_MODELS: another model, with its own quota, answers when the main one cannot."""

    OK = SimpleNamespace(parsed=ExampleResponse(answer="ok"), usage_metadata=None)

    async def _run(self, side_effect, fallbacks="backup-a", backoff=30):
        generate = AsyncMock(side_effect=side_effect)
        with patch.object(gemini_client.aio.models, "generate_content", generate), \
             patch("app.core.gemini_client.settings.gemini_model", "main"), \
             patch("app.core.gemini_client.settings.gemini_fallback_models", fallbacks), \
             patch("app.core.gemini_client.settings.llm_retry_backoff_seconds", backoff):
            try:
                result = await generate_structured_response(
                    operation="test", system_instruction="s", user_content="u",
                    response_model=ExampleResponse, max_output_tokens=40)
            except APIError as error:
                result = error
        return result, [call.kwargs["model"] for call in generate.await_args_list]

    async def test_overloaded_or_rate_limited_model_is_replaced_without_waiting(self):
        for code in (429, 503):
            started = time.monotonic()
            result, models = await self._run([APIError(code, {"error": {"message": "busy"}}), self.OK])
            self.assertEqual((result.answer, models), ("ok", ["main", "backup-a"]))
            self.assertLess(time.monotonic() - started, 1)

    async def test_slow_model_is_replaced(self):
        result, models = await self._run([asyncio.TimeoutError(), self.OK])
        self.assertEqual((result.answer, models), ("ok", ["main", "backup-a"]))

    async def test_backs_off_only_after_every_model_failed(self):
        busy = APIError(503, {"error": {"message": "busy"}})
        result, models = await self._run([busy, busy, self.OK], backoff=0)
        self.assertEqual((result.answer, models), ("ok", ["main", "backup-a", "main"]))

    async def test_every_listed_model_gets_a_turn(self):
        busy = APIError(429, {"error": {"message": "busy"}})
        _, models = await self._run([busy] * 9, fallbacks=" b, c ,d,main,", backoff=0)
        self.assertEqual(models, ["main", "b", "c", "d"])

    async def test_a_bad_request_is_not_sent_to_another_model(self):
        result, models = await self._run([APIError(400, {"error": {"message": "bad"}})])
        self.assertEqual((result.code, models), (400, ["main"]))
