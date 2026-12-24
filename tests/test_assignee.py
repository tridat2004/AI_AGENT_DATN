import unittest
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from app.api.routes.assignee import AssigneePick, AssigneeRequest, AssigneeResponse, recommend_assignee

MODEL = "app.api.routes.assignee.generate_structured_response"


def request(title: str, count: int = 4) -> AssigneeRequest:
    return AssigneeRequest.model_validate(dict(
        task=dict(title=title, requiredSkills=[dict(name="React", level=3)]),
        candidates=[dict(id=f"M{i + 1}", weeklyHours=40, skills=[dict(name="React", level=3)], skillFit=1, openTasks=0,
                         overdueTasks=0, overload=dict(days=0, hours=0), recentTasks=[]) for i in range(count)]))


def picks(*rows) -> AssigneeResponse:
    return AssigneeResponse(picks=[AssigneePick(id=i, score=s, reason=r, risk="") for i, s, r in rows])


class AssigneeTests(unittest.IsolatedAsyncioTestCase):
    async def test_returns_the_ranking_and_caches_it(self):
        with patch(MODEL, new_callable=AsyncMock) as model:
            model.return_value = picks(("M2", 70, "b"), ("M3", 90, " a "), ("M1", 70, "c"))
            result = await recommend_assignee(request("cached"))
            self.assertEqual([(p.id, p.reason) for p in result.picks], [("M3", "a"), ("M2", "b"), ("M1", "c")])
            await recommend_assignee(request("cached"))
            model.assert_awaited_once()

    async def test_asks_for_no_more_picks_than_candidates(self):
        with patch(MODEL, new_callable=AsyncMock) as model:
            model.return_value = picks(("M1", 80, "only one"))
            self.assertEqual(len((await recommend_assignee(request("single", count=1))).picks), 1)
            self.assertIn("Number of picks: 1", model.call_args.kwargs["system_instruction"])

    async def test_rejects_unusable_rankings(self):
        bad = {
            "unknown person": picks(("M1", 90, "a"), ("M2", 80, "b"), ("M9", 70, "c")),
            "duplicate": picks(("M1", 90, "a"), ("M1", 80, "b"), ("M2", 70, "c")),
            "too few": picks(("M1", 90, "a")),
            "score out of range": picks(("M1", 900, "a"), ("M2", 80, "b"), ("M3", 70, "c")),
            "no reason": picks(("M1", 90, " "), ("M2", 80, "b"), ("M3", 70, "c")),
        }
        for name, output in bad.items():
            with self.subTest(name), patch(MODEL, new_callable=AsyncMock, return_value=output):
                with self.assertRaises(HTTPException) as error:
                    await recommend_assignee(request(name))
                self.assertEqual(error.exception.status_code, 502)


if __name__ == "__main__":
    unittest.main()
