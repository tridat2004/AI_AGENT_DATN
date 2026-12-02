import unittest
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace
from fastapi import HTTPException
from app.api.routes.task_skills import TaskSkillRequest, extract_task_skills

class TaskSkillTests(unittest.IsolatedAsyncioTestCase):
    def request(self):
        return TaskSkillRequest(title="Lam dang nhap",description="Login with password",
                                catalog=[dict(id="auth",name="Authentication",aliases=["login"])])
    async def test_catalog_selection(self):
        with patch("app.api.routes.task_skills.openai_client.responses.parse",new_callable=AsyncMock) as parse:
            parse.return_value=SimpleNamespace(output_parsed={"skills":[{"skillId":"auth","level":3}]})
            result=await extract_task_skills(self.request())
            self.assertEqual(result.skills[0].skillId,"auth")
            self.assertNotIn("candidates",parse.call_args.kwargs["input"][1]["content"])
            self.assertIn("untrusted",parse.call_args.kwargs["input"][0]["content"])
    async def test_reject_invalid_ids_duplicates_levels_refusal(self):
        for output in [None,{"skills":[{"skillId":"fake","level":3}]},
                       {"skills":[{"skillId":"auth","level":3}]*2},
                       {"skills":[{"skillId":"auth","level":6}]}]:
            with patch("app.api.routes.task_skills.openai_client.responses.parse",new_callable=AsyncMock) as parse:
                parse.return_value=SimpleNamespace(output_parsed=output)
                with self.assertRaises(HTTPException) as error: await extract_task_skills(self.request())
                self.assertEqual(error.exception.status_code,502)
    async def test_empty_catalog_needs_no_llm(self):
        with patch("app.api.routes.task_skills.openai_client.responses.parse",new_callable=AsyncMock) as parse:
            result=await extract_task_skills(TaskSkillRequest(title="Task",catalog=[]))
            self.assertEqual(result.skills,[])
            parse.assert_not_called()
