import logging
from typing import Any


logger = logging.getLogger("uvicorn.error")


def log_gemini_usage(operation: str, response: Any) -> None:
    """Log token counts without logging prompts, project data, or API keys."""
    usage = getattr(response, "usage_metadata", None)
    if usage is None:
        return

    logger.info(
        "Gemini usage operation=%s input=%s cached=%s output=%s total=%s",
        operation,
        getattr(usage, "prompt_token_count", 0),
        getattr(usage, "cached_content_token_count", 0),
        getattr(usage, "candidates_token_count", 0),
        getattr(usage, "total_token_count", 0),
    )
