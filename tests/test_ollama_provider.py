import json
import unittest
from unittest.mock import patch

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ValidationError

from app.core import ollama_client
from app.core.ai_provider import generate_structured_response, get_chat_model
from app.core.config import Settings, settings
from app.core.gemini_errors import GeminiOutputError, handle_gemini_errors
from app.core.llm import Message, ToolResult
from app.core.ollama_client import OllamaChatModel
from app.services.sprint_agent.agent import TOOLS, run_sprint_agent
from tests.test_sprint_agent import GOOD_PLAN, request


class Answer(BaseModel):
    label: str


class FakeOllama:
    """Scripted /api/chat server; records request bodies."""

    def __init__(self, replies):
        self.replies, self.requests = list(replies), []

    def handler(self, req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/api/chat"
        self.requests.append(json.loads(req.content))
        reply = self.replies.pop(0)
        return reply if isinstance(reply, httpx.Response) else httpx.Response(200, json={"message": reply})

    def __enter__(self):
        ollama_client.transport = httpx.MockTransport(self.handler)
        self._provider = patch.object(settings, "llm_provider", "ollama")
        self._provider.start()
        return self

    def __exit__(self, *exc):
        ollama_client.transport = None
        self._provider.stop()


def tool_call(name, **args):
    return {"role": "assistant", "content": f"checking {name}", "tool_calls": [{"function": {"name": name, "arguments": args}}]}


class OllamaStructuredTests(unittest.IsolatedAsyncioTestCase):
    async def test_dispatches_to_ollama_with_json_schema_format(self):
        with FakeOllama([{"role": "assistant", "content": '{"label": "ok"}'}]) as server:
            result = await generate_structured_response(operation="t", system_instruction="sys", user_content="data",
                                                        response_model=Answer, max_output_tokens=50)
        self.assertEqual(result.label, "ok")
        body = server.requests[0]
        self.assertEqual(body["model"], settings.ollama_model)
        self.assertEqual(body["format"]["properties"]["label"]["type"], "string")
        self.assertEqual([m["role"] for m in body["messages"]], ["system", "user"])
        self.assertFalse(body["stream"])
        self.assertEqual(body["options"]["num_predict"], 50)

    async def test_empty_or_invalid_output_is_an_error(self):
        with FakeOllama([{"content": ""}, {"content": '{"wrong": 1}'}]):
            with self.assertRaises(GeminiOutputError):
                await generate_structured_response(operation="t", system_instruction="s", user_content="u",
                                                   response_model=Answer, max_output_tokens=10)
            with self.assertRaises(ValidationError):
                await generate_structured_response(operation="t", system_instruction="s", user_content="u",
                                                   response_model=Answer, max_output_tokens=10)

    async def test_missing_model_maps_to_actionable_503(self):
        @handle_gemini_errors
        async def call():
            return await generate_structured_response(operation="t", system_instruction="s", user_content="u",
                                                      response_model=Answer, max_output_tokens=10)
        with FakeOllama([httpx.Response(404, json={"error": "model not found"})]):
            with self.assertRaises(HTTPException) as error:
                await call()
        self.assertEqual(error.exception.status_code, 503)
        self.assertIn("ollama pull", error.exception.detail)


class OllamaAgentTests(unittest.IsolatedAsyncioTestCase):
    async def test_parses_tool_calls_including_string_arguments(self):
        reply = {"role": "assistant", "content": "", "tool_calls": [
            {"function": {"name": "find_candidates", "arguments": '{"taskCodes": ["SHOP-1"]}'}}]}
        with FakeOllama([reply]) as server:
            turn = await OllamaChatModel().next_turn(system="s", messages=[Message(role="user", text="go")], tools=TOOLS)
        self.assertEqual((turn.tool_calls[0].name, turn.tool_calls[0].args), ("find_candidates", {"taskCodes": ["SHOP-1"]}))
        sent_tools = server.requests[0]["tools"]
        self.assertEqual(sent_tools[0]["type"], "function")
        self.assertEqual(len(sent_tools), len(TOOLS))

    def test_history_uses_tool_role_messages(self):
        history = [Message(role="user", text="go"),
                   Message(role="tool", results=[ToolResult("1", "get_backlog", {"tasks": []})])]
        converted = OllamaChatModel._messages("sys", history)
        self.assertEqual([m["role"] for m in converted], ["system", "user", "tool"])
        self.assertEqual(converted[2]["tool_name"], "get_backlog")

    async def test_full_agent_run_on_local_model(self):
        replies = [tool_call("get_backlog"), tool_call("find_candidates", taskCodes=["SHOP-1", "SHOP-2", "SHOP-3"]),
                   tool_call("check_plan", assignments=GOOD_PLAN), tool_call("submit_plan", assignments=GOOD_PLAN, summary="ok")]
        with FakeOllama(replies) as server:
            result = await run_sprint_agent(request(), get_chat_model("sprint_agent"))
        self.assertTrue(result.completedByAgent)
        self.assertEqual(result.model, settings.ollama_model)
        # Second request carries the first tool result back as a tool message.
        self.assertEqual(server.requests[1]["messages"][-1]["role"], "tool")


class SettingsTests(unittest.TestCase):
    def test_gemini_requires_key_but_ollama_does_not(self):
        with self.assertRaises(ValidationError):
            Settings(_env_file=None, llm_provider="gemini", gemini_api_key="")
        local = Settings(_env_file=None, llm_provider="ollama", gemini_api_key="", ollama_model="qwen2.5:3b")
        self.assertEqual(local.active_model, "qwen2.5:3b")


if __name__ == "__main__":
    unittest.main()
