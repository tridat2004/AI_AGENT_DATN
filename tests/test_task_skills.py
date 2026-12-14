import unittest
from unittest.mock import AsyncMock, patch
from fastapi import HTTPException
from pydantic import ValidationError
from app.api.routes.task_skills import TaskSkill, TaskSkillRequest, TaskSkillResponse, extract_task_skills

class TaskSkillTests(unittest.IsolatedAsyncioTestCase):
    def request(self):
        return TaskSkillRequest(title="Lam dang nhap",description="Login with password",
                                catalog=[dict(id="auth",name="Authentication",aliases=["login"])])
    def test_response_schema_omits_unsupported_additional_properties(self):
        schema = TaskSkillResponse.model_json_schema()
        self.assertNotIn("additionalProperties", schema)
        self.assertNotIn("additionalProperties", schema["$defs"]["TaskSkill"])
        with self.assertRaises(ValidationError):
            TaskSkillResponse.model_validate({"skills": [{"skillId": "auth", "level": 3, "extra": True}]})

    async def test_catalog_selection(self):
        with patch("app.api.routes.task_skills.generate_structured_response",new_callable=AsyncMock) as generate:
            generate.return_value=TaskSkillResponse(skills=[TaskSkill(skillId="auth",level=3)])
            result=await extract_task_skills(self.request())
            self.assertEqual(result.skills[0].skillId,"auth")
            self.assertNotIn("candidates",generate.call_args.kwargs["user_content"])
            self.assertIn("untrusted",generate.call_args.kwargs["system_instruction"])
    async def test_reject_invalid_ids_duplicates_levels_refusal(self):
        for output in [TaskSkillResponse(skills=[TaskSkill(skillId="fake",level=3)]),
                       TaskSkillResponse(skills=[TaskSkill(skillId="auth",level=3)]*2)]:
            with patch("app.api.routes.task_skills.generate_structured_response",new_callable=AsyncMock) as generate:
                generate.return_value=output
                with self.assertRaises(HTTPException) as error: await extract_task_skills(self.request())
                self.assertEqual(error.exception.status_code,502)
    async def test_empty_catalog_needs_no_llm(self):
        with patch("app.api.routes.task_skills.generate_structured_response",new_callable=AsyncMock) as generate:
            result=await extract_task_skills(TaskSkillRequest(title="Task",catalog=[]))
            self.assertEqual(result.skills,[])
            generate.assert_not_called()
