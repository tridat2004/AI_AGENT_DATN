from typing import TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

from app.core.config import settings
from app.core.gemini_errors import GeminiOutputError
from app.core.gemini_usage import log_gemini_usage
from app.core.gemini_retry import generate_with_fallback


ResponseModel = TypeVar("ResponseModel", bound=BaseModel)

# Only created when a key is configured (it is optional when LLM_PROVIDER=ollama).
gemini_client = (
    genai.Client(api_key=settings.gemini_api_key.get_secret_value())
    if settings.gemini_api_key and settings.gemini_api_key.get_secret_value()
    else None
)


async def generate_structured_response(
    *,
    operation: str,
    system_instruction: str,
    user_content: str,
    response_model: type[ResponseModel],
    max_output_tokens: int,
) -> ResponseModel:
    if gemini_client is None:
        raise GeminiOutputError("Gemini is not configured")
    # A user is waiting, so the whole call (retries included) has a time cap.
    response, _ = await generate_with_fallback(
        gemini_client, settings.gemini_models,
        contents=user_content,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_mime_type="application/json",
            response_schema=response_model,
            max_output_tokens=max_output_tokens,
        ),
        call_timeout=settings.gemini_timeout_seconds,
        retries=settings.llm_retries,
        backoff=settings.llm_retry_backoff_seconds,
        timeout_retries=1,
        total_timeout=settings.llm_total_timeout_seconds,
    )
    log_gemini_usage(operation, response)

    parsed = response.parsed
    if parsed is None:
        raise GeminiOutputError(f"Gemini returned no structured output for {operation}")
    return response_model.model_validate(parsed)
