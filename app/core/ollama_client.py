"""Local models through Ollama's native /api/chat (structured output via `format`, tools via `tools`)."""
import json
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel

from app.core.config import settings
from app.core.gemini_errors import GeminiOutputError
from app.core.llm import Message, ModelTurn, ToolCall, ToolSpec

ResponseModel = TypeVar("ResponseModel", bound=BaseModel)

# Tests inject an httpx.MockTransport here; production uses the real network.
transport: httpx.AsyncBaseTransport | None = None


async def ollama_chat(payload: dict[str, Any]) -> dict[str, Any]:
    async with httpx.AsyncClient(base_url=settings.ollama_base_url, timeout=settings.ollama_timeout_seconds,
                                 transport=transport) as client:
        response = await client.post("/api/chat", json={"stream": False, **payload})
        response.raise_for_status()
        return response.json()


def _options(max_tokens: int) -> dict[str, Any]:
    return {"temperature": 0, "num_predict": max_tokens, "num_ctx": settings.ollama_num_ctx}


async def generate_structured_ollama(*, operation: str, system_instruction: str, user_content: str,
                                     response_model: type[ResponseModel], max_output_tokens: int) -> ResponseModel:
    data = await ollama_chat({
        "model": settings.ollama_model,
        "messages": [{"role": "system", "content": system_instruction}, {"role": "user", "content": user_content}],
        "format": response_model.model_json_schema(),
        "options": _options(max_output_tokens),
    })
    content = (data.get("message") or {}).get("content") or ""
    if not content.strip():
        raise GeminiOutputError(f"Local model returned no structured output for {operation}")
    return response_model.model_validate_json(content)


class OllamaChatModel:
    """Tool-calling adapter for local models (use one trained for tools, e.g. qwen2.5 / llama3.1)."""

    def __init__(self, model: str | None = None):
        self.name = model or settings.ollama_model

    @staticmethod
    def _messages(system: str, messages: list[Message]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = [{"role": "system", "content": system}]
        for message in messages:
            if message.role == "user":
                out.append({"role": "user", "content": message.text})
            elif message.role == "assistant" and message.turn is not None:
                out.append(message.turn.raw or {"role": "assistant", "content": message.turn.text})
            elif message.role == "tool":
                out.extend({"role": "tool", "tool_name": r.name, "content": json.dumps(r.content, ensure_ascii=False)}
                           for r in message.results)
        return out

    async def next_turn(self, *, system: str, messages: list[Message], tools: list[ToolSpec]) -> ModelTurn:
        data = await ollama_chat({
            "model": self.name,
            "messages": self._messages(system, messages),
            "tools": [{"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.parameters}}
                      for t in tools],
            "options": _options(settings.agent_max_output_tokens),
        })
        message = data.get("message") or {}
        calls = []
        for index, call in enumerate(message.get("tool_calls") or []):
            function = call.get("function") or {}
            args = function.get("arguments") or {}
            if isinstance(args, str):  # some models emit a JSON string
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            calls.append(ToolCall(id=f"call-{len(messages)}-{index}", name=str(function.get("name") or ""),
                                  args=args if isinstance(args, dict) else {}))
        raw = {"role": "assistant", "content": message.get("content") or "", **({"tool_calls": message["tool_calls"]} if calls else {})}
        return ModelTurn(text=(message.get("content") or "").strip(), tool_calls=calls, raw=raw)
