import asyncio
from typing import TypeVar

from google import genai
from google.genai import errors, types
from pydantic import BaseModel

from app.core.config import settings
from app.core.gemini_errors import GeminiOutputError
from app.core.gemini_usage import log_gemini_usage
from app.core.llm import RETRYABLE_STATUS


ResponseModel = TypeVar("ResponseModel", bound=BaseModel)

# Only created when a key is configured (it is optional when LLM_PROVIDER=ollama).
gemini_client = (
    genai.Client(api_key=settings.gemini_api_key.get_secret_value())
    if settings.gemini_api_key and settings.gemini_api_key.get_secret_value()
    else None
)


async def _generate_with_retry(contents: str, config: types.GenerateContentConfig):
    """A user is waiting on one-shot calls, so rides out brief overloads (429/500/503) and one slow reply."""
    retries = settings.llm_retries
    timeouts_left = 1
    clock = asyncio.get_running_loop().time
    deadline = clock() + settings.llm_total_timeout_seconds
    for attempt in range(retries + 1):
        try:
            return await asyncio.wait_for(
                gemini_client.aio.models.generate_content(model=settings.gemini_model, contents=contents, config=config),
                timeout=min(settings.gemini_timeout_seconds, deadline - clock()),
            )
        except asyncio.TimeoutError:
            if timeouts_left == 0 or attempt == retries or clock() >= deadline:
                raise
            timeouts_left -= 1
        except errors.APIError as error:
            delay = settings.llm_retry_backoff_seconds * (2 ** attempt)
            if getattr(error, "code", None) not in RETRYABLE_STATUS or attempt == retries or clock() + delay >= deadline:
                raise
            await asyncio.sleep(delay)
    raise AssertionError("unreachable")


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
    response = await _generate_with_retry(user_content, types.GenerateContentConfig(
        system_instruction=system_instruction,
        response_mime_type="application/json",
        response_schema=response_model,
        max_output_tokens=max_output_tokens,
    ))
    log_gemini_usage(operation, response)

    parsed = response.parsed
    if parsed is None:
        raise GeminiOutputError(f"Gemini returned no structured output for {operation}")
    return response_model.model_validate(parsed)
