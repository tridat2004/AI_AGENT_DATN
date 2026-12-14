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
