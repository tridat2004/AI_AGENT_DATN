import logging
from typing import Any


logger = logging.getLogger("uvicorn.error")


def log_openai_usage(operation: str, response: Any) -> None:
    """Log token counts without logging prompts, project data, or API keys."""
    usage = getattr(response, "usage", None)
    if usage is None:
        return

    input_details = getattr(usage, "input_tokens_details", None)
    cached_tokens = getattr(input_details, "cached_tokens", 0)

    logger.info(
        "OpenAI usage operation=%s input=%s cached=%s output=%s total=%s",
        operation,
        usage.input_tokens,
        cached_tokens,
        usage.output_tokens,
        usage.total_tokens,
    )
