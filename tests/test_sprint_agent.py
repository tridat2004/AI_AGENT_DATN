import unittest
from types import SimpleNamespace

from app.core.llm import GeminiChatModel, Message, ModelTurn, ToolCall, ToolResult
from app.schemas.sprint_plan import SprintPlanRequest
from app.services.sprint_agent.agent import TOOLS, run_sprint_agent
from app.services.sprint_agent.workspace import SprintWorkspace

DAYS = ["2026-12-14", "2026-12-15", "2026-12-16"]


def request(**overrides):
    data = dict(
        projectName="Shop", startDate=DAYS[0], endDate=DAYS[-1],
        tasks=[
            dict(id="t1", code="SHOP-1", title="Build login API", priority="high", hours=12,
                 allocation=dict(days=DAYS, hoursPerDay=4),
                 requiredSkills=[dict(skillId="nest", name="NestJS", level=3)]),
            dict(id="t2", code="SHOP-2", title="Checkout page", priority="medium", hours=12,
                 allocation=dict(days=DAYS, hoursPerDay=4),
                 requiredSkills=[dict(skillId="react", name="React", level=3)]),
            dict(id="t3", code="SHOP-3", title="Data pipeline", hours=None, allocation=None,
                 requiredSkills=[dict(skillId="spark", name="Spark", level=3)]),
        ],
        members=[
            dict(id="u-an", fullName="An", weeklyHours=40, skills=[dict(skillId="nest", name="NestJS", level=4)],
                 dailyLoad={d: 2 for d in DAYS}),
            dict(id="u-binh", fullName="Binh", weeklyHours=40, skills=[dict(skillId="react", name="React", level=3),
                 dict(skillId="nest", name="NestJS", level=3)], dailyLoad={d: 6 for d in DAYS}),
        ],
    )
    data.update(overrides)
    return SprintPlanRequest.model_validate(data)


class ScriptedModel:
    """Plays back turns; records what the agent sent so tests can assert on tool results."""
    name = "scripted"

    def __init__(self, turns):
        self.turns = list(turns)
        self.seen: list[list[Message]] = []

    async def next_turn(self, *, system, messages, tools):
        self.seen.append(list(messages))
        return self.turns.pop(0) if self.turns else ModelTurn(text="thinking")


def call(name, **args):
    return ModelTurn(text=f"checking {name}", tool_calls=[ToolCall(id=name, name=name, args=args)])


GOOD_PLAN = [dict(taskCode="SHOP-1", member="M1", reason="NestJS 4/3"),
             dict(taskCode="SHOP-2", member="M2", reason="Only React dev"),
             dict(taskCode="SHOP-3", member=None, reason="Nobody knows Spark")]


class WorkspaceTests(unittest.TestCase):
    def test_candidates_use_skill_fit_and_free_hours(self):
        result = SprintWorkspace(request()).find_candidates(["shop-1", "SHOP-2"])
        self.assertEqual([r["task"] for r in result["results"]], ["SHOP-1", "SHOP-2"])
        best = result["results"][0]["candidates"][0]
        self.assertEqual((best["member"], best["skillFit"], best["freeHoursInTaskDays"]), ("M1", 1.0, 18.0))
        self.assertEqual(best["overloadIfAssigned"]["days"], 0)

    def test_check_plan_flags_overload_caused_by_plan(self):
        ws = SprintWorkspace(request())
        result = ws.check_plan([dict(taskCode="SHOP-1", member="M2"), dict(taskCode="SHOP-2", member="M2")])
        self.assertFalse(result["ok"])
        self.assertTrue(any("over capacity" in issue for issue in result["issues"]))
        self.assertEqual(result["tasksNotInPlan"], ["SHOP-3"])

    def test_overdue_work_compressed_into_one_day_is_accepted(self):
        req = request(tasks=[dict(id="t9", code="SHOP-9", title="Late", hours=35,
                                  allocation=dict(days=DAYS[:1], hoursPerDay=35))])
        item = SprintWorkspace(req).find_candidates("SHOP-9")["results"][0]
        self.assertEqual(item["candidates"][0]["overloadIfAssigned"]["days"], 1)

    def test_overdue_task_is_explained_and_flagged(self):
        late = dict(id="t9", code="SHOP-9", title="Late", hours=8, dueDate="2026-12-11",
                    allocation=dict(days=DAYS[:1], hoursPerDay=8), requiredSkills=[dict(skillId="nest", name="NestJS", level=3)])
        ws = SprintWorkspace(request(tasks=[late]))
        self.assertIn("overdue", ws.find_candidates(["SHOP-9"])["results"][0]["note"])
        assignments, _ = ws.finalize([dict(taskCode="SHOP-9", member="M1", reason="r")])
        self.assertIn("overdue", assignments[0].warnings)

    def test_submit_rejects_member_without_any_required_skill(self):
        ws = SprintWorkspace(request())
        with self.assertRaisesRegex(Exception, "none of the required skills"):
            ws.finalize([dict(taskCode="SHOP-1", member="M1", reason="r"), dict(taskCode="SHOP-2", member="M1", reason="r"),
                         dict(taskCode="SHOP-3", member=None, reason="r")])

    def test_greedy_fallback_avoids_overload_and_unskilled(self):
        assignments, _ = SprintWorkspace(request()).greedy_plan()
        by_task = {a.taskId: a.userId for a in assignments}
        self.assertEqual(by_task, {"t1": "u-an", "t2": "u-binh", "t3": None})


class AgentLoopTests(unittest.IsolatedAsyncioTestCase):
    async def test_agent_investigates_checks_and_submits(self):
        model = ScriptedModel([
            call("get_backlog"), call("find_candidates", taskCodes=["SHOP-1", "SHOP-2", "SHOP-3"]),
            call("check_plan", assignments=GOOD_PLAN),
            call("submit_plan", assignments=GOOD_PLAN, summary="Balanced."),
        ])
        result = await run_sprint_agent(request(), model)
        self.assertTrue(result.completedByAgent)
        self.assertEqual([a.userId for a in result.assignments], ["u-an", "u-binh", None])
        self.assertEqual([t.tool for t in result.trace], ["get_backlog", "find_candidates", "check_plan", "submit_plan"])
        # Tool output went back to the model as a tool message.
        tool_msg = model.seen[1][-1]
        self.assertEqual(tool_msg.role, "tool")
        self.assertEqual(len(tool_msg.results[0].content["tasks"]), 3)

    async def test_invalid_submission_is_returned_as_error_then_corrected(self):
        bad = [dict(taskCode="SHOP-1", member="M9", reason="x")]
        model = ScriptedModel([call("submit_plan", assignments=bad, summary="s"),
                               call("submit_plan", assignments=GOOD_PLAN, summary="fixed")])
        result = await run_sprint_agent(request(), model)
        self.assertTrue(result.completedByAgent)
        self.assertEqual(result.trace[0].kind, "error")
        self.assertIn("Unknown member", model.seen[1][-1].results[0].content["error"])

    async def test_incomplete_plan_and_unknown_tool_are_rejected(self):
        model = ScriptedModel([call("delete_everything"),
                               call("submit_plan", assignments=GOOD_PLAN[:1], summary="s")])
        result = await run_sprint_agent(request(), model, max_steps=2)
        self.assertFalse(result.completedByAgent)
        self.assertIn("Unknown tool", result.trace[0].output)
        self.assertIn("must cover every task", result.trace[1].output)

    async def test_budget_exhausted_uses_flagged_fallback(self):
        result = await run_sprint_agent(request(), ScriptedModel([]), max_steps=3)
        self.assertFalse(result.completedByAgent)
        self.assertEqual(len(result.assignments), 3)
        self.assertIn("rule-based", result.summary)

    def test_tool_schemas_are_objects(self):
        self.assertEqual({t.name for t in TOOLS}, {"get_backlog", "find_candidates", "get_member", "check_plan", "submit_plan"})
        self.assertTrue(all(t.parameters["type"] == "object" for t in TOOLS))


class GeminiAdapterTests(unittest.IsolatedAsyncioTestCase):
    async def test_parses_function_calls_and_echoes_raw_content(self):
        from google.genai import types
        content = types.Content(role="model", parts=[
            types.Part(text="Looking at the backlog."),
            types.Part(function_call=types.FunctionCall(name="get_backlog", args={})),
        ])
        captured = {}

        async def generate_content(**kwargs):
            captured.update(kwargs)
            return SimpleNamespace(candidates=[SimpleNamespace(content=content)], usage_metadata=None)

        client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content)))
        model = GeminiChatModel(client=client, model="test-model")
        turn = await model.next_turn(system="s", messages=[Message(role="user", text="go")], tools=TOOLS)
        self.assertEqual(turn.text, "Looking at the backlog.")
        self.assertEqual(turn.tool_calls[0].name, "get_backlog")
        self.assertEqual(len(captured["config"].tools[0].function_declarations), 5)

        history = [Message(role="user", text="go"), Message(role="assistant", turn=turn),
                   Message(role="tool", results=[ToolResult("1", "get_backlog", {"tasks": []})])]
        contents = model._contents(history)
        self.assertIs(contents[1], content)
        self.assertEqual(contents[2].parts[0].function_response.name, "get_backlog")

    async def test_rate_limit_is_retried_with_backoff(self):
        from unittest.mock import patch
        from google.genai import errors, types
        content = types.Content(role="model", parts=[types.Part(text="done")])
        calls = {"n": 0}

        async def generate_content(**kwargs):
            calls["n"] += 1
            if calls["n"] == 1:
                raise errors.APIError(429, {"error": {"message": "quota"}})
            return SimpleNamespace(candidates=[SimpleNamespace(content=content)], usage_metadata=None)

        client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content)))
        with patch("app.core.gemini_retry.asyncio.sleep") as sleep:
            turn = await GeminiChatModel(client=client, model="m").next_turn(system="s", messages=[], tools=TOOLS)
        self.assertEqual((turn.text, calls["n"]), ("done", 2))
        sleep.assert_awaited_once()

    async def test_stays_on_the_backup_model_after_a_switch_and_reports_both(self):
        from unittest.mock import patch
        from google.genai import errors, types
        content = types.Content(role="model", parts=[types.Part(text="done")])
        used = []

        async def generate_content(**kwargs):
            used.append(kwargs["model"])
            if len(used) == 2:
                raise errors.APIError(503, {"error": {"message": "overloaded"}})
            return SimpleNamespace(candidates=[SimpleNamespace(content=content)], usage_metadata=None)

        client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content)))
        with patch("app.core.llm.settings.gemini_model", "main"), \
             patch("app.core.llm.settings.gemini_fallback_models", "backup"), \
             patch("app.core.gemini_retry.asyncio.sleep") as sleep:
            model = GeminiChatModel(client=client)
            self.assertEqual(model.name, "main")
            for _ in range(3):
                await model.next_turn(system="s", messages=[], tools=TOOLS)
        self.assertEqual(used, ["main", "main", "backup", "backup"])
        self.assertEqual(model.name, "main + backup")
        sleep.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()


class StreamEndpointTests(unittest.TestCase):
    def events(self, model):
        import json
        from unittest.mock import patch
        from fastapi.testclient import TestClient
        from app.main import app
        body = request().model_dump()
        with patch("app.api.routes.sprint_plan.get_chat_model", return_value=model):
            with TestClient(app).stream("POST", "/api/v1/sprint-plan/stream", json=body) as response:
                self.assertEqual(response.headers["content-type"], "application/x-ndjson")
                return [json.loads(line) for line in response.iter_lines() if line]

    def test_streams_thinking_steps_then_result(self):
        model = ScriptedModel([call("get_backlog"), call("submit_plan", assignments=GOOD_PLAN, summary="ok")])
        events = self.events(model)
        self.assertEqual([e["type"] for e in events], ["thinking", "step", "thinking", "step", "result"])
        self.assertEqual(events[1]["data"]["tool"], "get_backlog")
        self.assertTrue(events[-1]["data"]["completedByAgent"])

    def test_model_failure_becomes_error_event(self):
        from google.genai import errors

        class Failing:
            name = "failing"

            async def next_turn(self, **kwargs):
                raise errors.APIError(401, {"error": {"message": "bad key"}})

        events = self.events(Failing())
        self.assertEqual(events[-1], {"type": "error", "status": 503, "detail": "Gemini API key is invalid or lacks access"})
