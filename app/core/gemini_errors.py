import asyncio
import logging
from functools import wraps
from typing import Any, Awaitable, Callable, TypeVar

import httpx
from fastapi import HTTPException
from google.genai import errors
from pydantic import ValidationError


T = TypeVar("T")
logger = logging.getLogger("uvicorn.error")


class GeminiOutputError(RuntimeError):
    """Raised when the model (Gemini or local) does not return a valid structured output."""


LLMOutputError = GeminiOutputError


def handle_gemini_errors(
    function: Callable[..., Awaitable[T]],
) -> Callable[..., Awaitable[T]]:
    @wraps(function)
    async def wrapper(*args: Any, **kwargs: Any) -> T:
        try:
            return await function(*args, **kwargs)
        except errors.APIError as error:
            status = getattr(error, "code", None)
            logger.warning(
                "Gemini API error status=%s message=%s",
                status,
                error.message,
            )
            if status == 429:
                raise HTTPException(
                    status_code=429,
                    detail="Gemini is rate limited or the API quota is exhausted",
                ) from error
            if status in (401, 403):
                raise HTTPException(
                    status_code=503,
                    detail="Gemini API key is invalid or lacks access",
                ) from error
            if status in (408, 504):
                raise HTTPException(
                    status_code=504,
                    detail="Gemini response timed out",
                ) from error
            raise HTTPException(
                status_code=503 if isinstance(status, int) and status >= 500 else 502,
                detail="Gemini API request failed",
            ) from error
        except (asyncio.TimeoutError, httpx.TimeoutException) as error:
            logger.warning("Gemini request timed out (%s)", type(error).__name__)
            raise HTTPException(
                status_code=504,
                detail="Gemini response timed out",
            ) from error
        except httpx.HTTPStatusError as error:
            # Raised by the local (Ollama) backend; Gemini errors arrive as errors.APIError above.
            status = error.response.status_code
            logger.warning("Local model server error status=%s", status)
            if status == 404:
                raise HTTPException(status_code=503, detail="Local model is not installed. Run: ollama pull <model>") from error
            raise HTTPException(status_code=503 if status >= 500 else 502, detail="Local model request failed") from error
        except httpx.HTTPError as error:
            logger.warning("AI model transport error (%s)", type(error).__name__)
            raise HTTPException(
                status_code=503,
                detail="Could not connect to the AI model server",
            ) from error
        except (GeminiOutputError, ValidationError) as error:
            raise HTTPException(
                status_code=502,
                detail="Gemini returned an invalid structured response",
            ) from error

    return wrapper
