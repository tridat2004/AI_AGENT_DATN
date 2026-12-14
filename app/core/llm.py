"""Provider-neutral types for tool-using (agentic) conversations.

The agent loop only talks to `ChatModel`; each provider adapter translates these
types to its own wire format. Provider-specific data that must be echoed back
(for example Gemini thought signatures) travels in `ModelTurn.raw`.
"""
import asyncio
import itertools
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from app.core.config import settings
from app.core.gemini_usage import log_gemini_usage


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    args: dict[str, Any]


@dataclass
class ModelTurn:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    raw: Any = None


@dataclass(frozen=True)
class ToolResult:
    call_id: str
    name: str
    content: dict[str, Any]


@dataclass
class Message:
    role: Literal["user", "assistant", "tool"]
    text: str = ""
    turn: ModelTurn | None = None
    results: list[ToolResult] = field(default_factory=list)


class ChatModel(Protocol):
    name: str

    async def next_turn(self, *, system: str, messages: list[Message], tools: list[ToolSpec]) -> ModelTurn: ...


# 429 rate limited, 500/503 transient server errors (e.g. "model is overloaded").
RETRYABLE_STATUS = {429, 500, 503}


class GeminiChatModel:
    """Gemini adapter using manual function calling (the agent loop executes tools itself)."""

    def __init__(self, client: Any = None, model: str | None = None, operation: str = "agent"):
        if client is None:
            from app.core.gemini_client import gemini_client
            client = gemini_client
        self.client = client
        self.name = model or settings.gemini_model
        self.operation = operation
        self._ids = itertools.count(1)

    def _contents(self, messages: list[Message]) -> list[Any]:
        from google.genai import types

        contents: list[Any] = []
        for message in messages:
            if message.role == "user":
                contents.append(types.Content(role="user", parts=[types.Part(text=message.text)]))
            elif message.role == "assistant" and message.turn is not None:
                # Echo the original content so Gemini keeps its thought signatures.
                contents.append(message.turn.raw)
            elif message.role == "tool":
                contents.append(types.Content(role="user", parts=[
                    types.Part.from_function_response(name=r.name, response=r.content) for r in message.results
                ]))
        return contents

    async def _generate(self, contents: list[Any], config: Any) -> Any:
        """One model call. An agent run makes many calls, so rate limits and transient overloads are retried with backoff."""
        from google.genai import errors

        for attempt in range(settings.agent_rate_limit_retries + 1):
            try:
                return await asyncio.wait_for(
                    self.client.aio.models.generate_content(model=self.name, contents=contents, config=config),
                    timeout=settings.gemini_timeout_seconds,
                )
            except errors.APIError as error:
                if getattr(error, "code", None) not in RETRYABLE_STATUS or attempt == settings.agent_rate_limit_retries:
                    raise
                await asyncio.sleep(settings.agent_rate_limit_backoff_seconds * (2 ** attempt))
        raise AssertionError("unreachable")

    async def next_turn(self, *, system: str, messages: list[Message], tools: list[ToolSpec]) -> ModelTurn:
        from google.genai import types

        config = types.GenerateContentConfig(
            system_instruction=system,
            tools=[types.Tool(function_declarations=[
                types.FunctionDeclaration(name=t.name, description=t.description, parameters_json_schema=t.parameters)
                for t in tools
            ])],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            max_output_tokens=settings.agent_max_output_tokens,
        )
        response = await self._generate(self._contents(messages), config)
        log_gemini_usage(self.operation, response)
        candidate = (response.candidates or [None])[0]
        content = getattr(candidate, "content", None)
        if content is None:
            return ModelTurn(raw=types.Content(role="model", parts=[types.Part(text="")]))
        text, calls = [], []
        for part in content.parts or []:
            if part.function_call is not None:
                call = part.function_call
                calls.append(ToolCall(id=call.id or f"call-{next(self._ids)}", name=call.name or "", args=dict(call.args or {})))
            elif part.text and not part.thought:
                text.append(part.text)
        return ModelTurn(text="\n".join(text).strip(), tool_calls=calls, raw=content)
