import unittest
from unittest.mock import AsyncMock, patch
from fastapi import HTTPException
from pydantic import ValidationError
from app.api.routes.skill_import import ImportRequest, ImportResponse, extract_skills

class SkillImportTests(unittest.IsolatedAsyncioTestCase):
    async def test_catalog_suggestions(self):
        request = ImportRequest(text="I build APIs with Python.", catalog=[dict(id="python", name="Python")])
        with patch("app.api.routes.skill_import.generate_structured_response", new_callable=AsyncMock) as generate:
            generate.return_value = ImportResponse(skills=[{"skillId": "python", "level": 3}])
            result = await extract_skills(request)
            self.assertEqual(result.skills[0].skillId, "python")
            self.assertIn("untrusted", generate.call_args.kwargs["system_instruction"])
            self.assertIn("python", generate.call_args.kwargs["user_content"])

    async def test_invalid_model_outputs_are_rejected(self):
        request = ImportRequest(text="I build APIs with Python.", catalog=[dict(id="python", name="Python")])
        for result in [ImportResponse(skills=[{"skillId": "invented", "level": 3}]),
                       ImportResponse(skills=[{"skillId": "python", "level": 3}] * 2)]:
            with self.subTest(result=result):
                with patch("app.api.routes.skill_import.generate_structured_response", new_callable=AsyncMock) as generate:
                    generate.return_value = result
                    with self.assertRaises(HTTPException) as error:
                        await extract_skills(request)
                    self.assertEqual(error.exception.status_code, 502)

    def test_input_limits(self):
        for text in ["short", "x" * 12001]:
            with self.assertRaises(ValidationError):
                ImportRequest(text=text, catalog=[])
