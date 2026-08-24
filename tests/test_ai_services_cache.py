import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.core.ai_cache import ai_response_cache
from app.schemas.project_summary import (
    ProjectSummaryRequest,
    ProjectSummaryResponse,
)
from app.services import project_summary_service


class AIServiceCacheTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        await ai_response_cache.clear()

    async def test_project_summary_skips_second_openai_call(self) -> None:
        payload = ProjectSummaryRequest.model_validate({
            "project": {
                "id": "project-1",
                "name": "Demo",
                "projectKey": "DEMO",
                "description": None,
            },
            "taskSummary": {
                "totalTasks": 0,
                "byStatus": [],
            },
            "prioritySummary": [],
            "workloadSummary": [],
            "dueSummary": {
                "overdueTasks": 0,
                "dueToday": 0,
                "dueThisWeek": 0,
            },
            "aiUsageSummary": {
                "totalRecommendations": 0,
                "latestRecommendation": None,
            },
            "recentActivities": [],
        })
        parsed_output = ProjectSummaryResponse(
            overallSummary="Project has no tasks.",
            projectHealth="good",
            topRisks=[],
            teamWorkloadSummary="No assigned workload.",
            recommendedActions=["Create the first task."],
            shortPMSummary="No active work yet.",
        )
        usage = SimpleNamespace(
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            input_tokens_details=SimpleNamespace(cached_tokens=0),
        )
        parse_mock = AsyncMock(
            return_value=SimpleNamespace(
                output_parsed=parsed_output,
                usage=usage,
            ),
        )

        with patch.object(
            project_summary_service.openai_client.responses,
            "parse",
            parse_mock,
        ):
            first = await project_summary_service.generate_project_summary(
                payload,
            )
            second = await project_summary_service.generate_project_summary(
                payload,
            )

        self.assertEqual(parse_mock.await_count, 1)
        self.assertEqual(first, second)
        self.assertIsNot(first, second)

        user_content = parse_mock.await_args.kwargs["input"][1]["content"]
        self.assertNotIn('"description":null', user_content)
        self.assertNotIn('"latestRecommendation":null', user_content)
