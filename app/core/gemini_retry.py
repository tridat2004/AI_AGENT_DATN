"""Retries and model fallback shared by one-shot Gemini calls and the agent."""
import asyncio
import logging
from typing import Any

from google.genai import errors

logger = logging.getLogger(__name__)

# 429 rate limited, 500/503 transient server errors (e.g. "model is overloaded").
RETRYABLE_STATUS = {429, 500, 503}


async def generate_with_fallback(client: Any, models: list[str], *, contents: Any, config: Any, call_timeout: float,
                                 retries: int, backoff: float, timeout_retries: int = 0,
                                 total_timeout: float | None = None) -> tuple[Any, str]:
    """Returns the response and the model that gave it.

    A busy or slow model is replaced by the next one at once; backoff starts only after every model
    has failed. Other errors (bad request, bad key) are raised, since another model would not help.
    """
    clock = asyncio.get_running_loop().time
    deadline = clock() + total_timeout if total_timeout is not None else float("inf")
    attempts = max(retries + 1, len(models))
    timeouts_left = max(timeout_retries, len(models) - 1)
    for attempt in range(attempts):
        model = models[attempt % len(models)]
        last = attempt == attempts - 1
        delay = 0.0
        try:
            response = await asyncio.wait_for(
                client.aio.models.generate_content(model=model, contents=contents, config=config),
                timeout=min(call_timeout, deadline - clock()),
            )
            return response, model
        except asyncio.TimeoutError:
            if last or timeouts_left == 0 or clock() >= deadline:
                raise
            timeouts_left -= 1
            reason = "timeout"
        except errors.APIError as error:
            if (attempt + 1) % len(models) == 0:
                delay = backoff * (2 ** (attempt // len(models)))
            if getattr(error, "code", None) not in RETRYABLE_STATUS or last or clock() + delay >= deadline:
                raise
            reason = f"status={error.code}"
        logger.warning("Gemini model %s failed (%s); trying %s", model, reason, models[(attempt + 1) % len(models)])
        if delay:
            await asyncio.sleep(delay)
    raise AssertionError("unreachable")
