"""Every HTTP route, with broken input and with a broken model: a clear status, never a crash or a leaked detail."""
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient
from google.genai import errors

from pydantic import SecretStr

from app.core.config import Settings, settings
from app.main import app

UUID = "11111111-1111-4111-8111-111111111111"
TASK = dict(id=UUID, taskCode="A-1", title="Build page", statusCode="todo", statusName="To Do", priorityCode="high", priorityName="High", updatedAt="2026-01-01")
PROJECT = dict(project=dict(id=UUID, name="Shop", projectKey="SHOP"), taskSummary=dict(totalTasks=1, byStatus=[]), prioritySummary=[],
               workloadSummary=[], dueSummary=dict(overdueTasks=0, dueToday=0, dueThisWeek=0), recentActivities=[], tasks=[TASK])
AI_USAGE = dict(totalRecommendations=0, latestRecommendation=None)
SKILL = dict(id=UUID, name="React", category="Frontend", aliases=[])
# One valid body per route that asks the model for a one-shot answer.
MODEL_ROUTES = {
    "/api/v1/project-summary": PROJECT | dict(aiUsageSummary=AI_USAGE),
    "/api/v1/project-risk-summary": PROJECT,
    "/api/v1/project-draft": dict(name="Shop", idea="Sell shoes"),
    "/api/v1/task-skills/extract": dict(title="Build page", description="", catalog=[SKILL]),
    "/api/v1/skills-extract": dict(text="Built React apps for five years at a shop", catalog=[SKILL]),
}
LEAK = "private upstream detail"


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, raise_server_exceptions=False)

    def post_with_model(self, path, body, **model):
        with patch("app.core.gemini_client.generate_structured_response", new=AsyncMock(**model)) as call:
            response = self.client.post(path, json=body)
        call.assert_awaited()
        return response

    def test_every_route_rejects_an_unusable_body(self):
        paths = [path for path, item in self.client.get("/openapi.json").json()["paths"].items() if "post" in item]
        self.assertGreaterEqual(len(paths), 10)
        for path in paths:
            for request in (dict(json={}), dict(json=[]), dict(json=None), dict(content=b"{not json", headers={"Content-Type": "application/json"})):
                with self.subTest(path=path, request=request):
                    response = self.client.post(path, **request)
                    self.assertTrue(400 <= response.status_code < 500, response.status_code)

    def test_model_failures_become_clear_errors(self):
        failures = {
            "busy": (errors.APIError(429, {"error": {"message": LEAK}}), {429}),
            "down": (errors.APIError(503, {"error": {"message": LEAK}}), {502, 503}),
            "bad key": (errors.APIError(400, {"error": {"message": LEAK}}), {502, 503}),
            "slow": (TimeoutError(LEAK), {504}),
            "http timeout": (httpx.ReadTimeout(LEAK), {504}),
            "no network": (httpx.ConnectError(LEAK), {502, 503}),
        }
        for path, body in MODEL_ROUTES.items():
            for name, (error, expected) in failures.items():
                with self.subTest(path=path, failure=name):
                    response = self.post_with_model(path, body, side_effect=error)
                    self.assertIn(response.status_code, expected, response.text)
                    self.assertNotIn(LEAK, response.text)

    def test_service_key_is_required_once_configured(self):
        with patch.object(settings, "ai_service_api_key", SecretStr("shared")):
            for headers in ({}, {"X-API-Key": "wrong"}, {"X-API-Key": "kh\u00f4ng".encode()}):
                self.assertEqual(self.client.post("/api/v1/recommend", json={}, headers=headers).status_code, 401)
            self.assertEqual(self.client.post("/api/v1/recommend", json={}, headers={"X-API-Key": "shared"}).status_code, 422)
            self.assertEqual(self.client.get("/health").status_code, 200)

    def test_production_needs_a_service_key(self):
        base = dict(_env_file=None, app_env="production", gemini_api_key="x")
        with self.assertRaises(ValueError):
            Settings(**base, ai_service_api_key="")
        self.assertEqual(Settings(**base, ai_service_api_key="shared").service_key, "shared")

    def test_unknown_route_and_health(self):
        self.assertEqual(self.client.get("/health").status_code, 200)
        self.assertEqual(self.client.post("/api/v1/nope").status_code, 404)


if __name__ == "__main__":
    unittest.main()
