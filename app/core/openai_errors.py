from functools import wraps
from typing import Any, Awaitable, Callable, TypeVar

import openai
from fastapi import HTTPException
from pydantic import ValidationError


T = TypeVar("T")


class OpenAIOutputError(RuntimeError):
    """Raised when OpenAI does not return a parsed structured output."""


def handle_openai_errors(
    function: Callable[..., Awaitable[T]],
) -> Callable[..., Awaitable[T]]:
    @wraps(function)
    async def wrapper(*args: Any, **kwargs: Any) -> T:
        try:
            return await function(*args, **kwargs)

        except openai.AuthenticationError as error:
            raise HTTPException(
                status_code=503,
                detail="OpenAI API key không hợp lệ",
            ) from error

        except openai.RateLimitError as error:
            raise HTTPException(
                status_code=429,
                detail="OpenAI đang giới hạn số lượng request",
            ) from error

        except openai.APITimeoutError as error:
            raise HTTPException(
                status_code=504,
                detail="OpenAI phản hồi quá thời gian",
            ) from error

        except openai.APIConnectionError as error:
            raise HTTPException(
                status_code=503,
                detail="Không thể kết nối tới OpenAI",
            ) from error

        except openai.APIStatusError as error:
            raise HTTPException(
                status_code=502,
                detail="OpenAI trả về lỗi",
            ) from error

        except (OpenAIOutputError, ValidationError) as error:
            raise HTTPException(
                status_code=502,
                detail="Kết quả OpenAI không đúng định dạng",
            ) from error

    return wrapper
