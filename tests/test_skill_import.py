import unittest
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace
from fastapi import HTTPException
from pydantic import ValidationError
from app.api.routes.skill_import import ImportRequest, extract_skills

class SkillImportTests(unittest.IsolatedAsyncioTestCase):
    async def test_catalog_suggestions(self):
        request = ImportRequest(text="I build APIs with Python.", catalog=[dict(id="python", name="Python")])
        with patch("app.api.routes.skill_import.openai_client.responses.parse", new_callable=AsyncMock) as parse:
            parse.return_value = SimpleNamespace(output_parsed={"skills": [{"skillId": "python", "level": 3}]})
            result = await extract_skills(request)
            self.assertEqual(result.skills[0].skillId, "python")
            self.assertIn("untrusted", parse.call_args.kwargs["input"][0]["content"])

    async def test_invalid_model_outputs_are_rejected(self):
        request = ImportRequest(text="I build APIs with Python.", catalog=[dict(id="python", name="Python")])
        for result in [None, {"skills": [{"skillId": "invented", "level": 3}]},
                       {"skills": [{"skillId": "python", "level": 6}]},
                       {"skills": [{"skillId": "python", "level": 3}] * 2}]:
            with self.subTest(result=result):
                with patch("app.api.routes.skill_import.openai_client.responses.parse", new_callable=AsyncMock) as parse:
                    parse.return_value = SimpleNamespace(output_parsed=result)
                    with self.assertRaises(HTTPException) as error:
                        await extract_skills(request)
                    self.assertEqual(error.exception.status_code, 502)

    def test_input_limits(self):
        for text in ["short", "x" * 12001]:
            with self.assertRaises(ValidationError):
                ImportRequest(text=text, catalog=[])
