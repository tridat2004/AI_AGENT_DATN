"""Single entry point that picks the model backend from LLM_PROVIDER.

Features call `generate_structured_response` (one-shot JSON) or `get_chat_model`
(tool-calling agent) and never import a provider directly.
"""
from typing import TypeVar

from pydantic import BaseModel

from app.core.config import settings
from app.core.llm import ChatModel, GeminiChatModel

ResponseModel = TypeVar("ResponseModel", bound=BaseModel)


async def generate_structured_response(*, operation: str, system_instruction: str, user_content: str,
                                       response_model: type[ResponseModel], max_output_tokens: int) -> ResponseModel:
    kwargs = dict(operation=operation, system_instruction=system_instruction, user_content=user_content,
                  response_model=response_model, max_output_tokens=max_output_tokens)
    if settings.llm_provider == "ollama":
        from app.core.ollama_client import generate_structured_ollama
        return await generate_structured_ollama(**kwargs)
    from app.core.gemini_client import generate_structured_response as generate_gemini
    return await generate_gemini(**kwargs)


def get_chat_model(operation: str) -> ChatModel:
    if settings.llm_provider == "ollama":
        from app.core.ollama_client import OllamaChatModel
        return OllamaChatModel()
    return GeminiChatModel(operation=operation)
