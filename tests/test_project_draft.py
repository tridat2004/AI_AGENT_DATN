import unittest
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace
from pydantic import ValidationError
from app.schemas.project_draft import ProjectDraftRequest, ProjectDraftResponse
from app.services.project_draft_service import generate_project_draft

class DraftTests(unittest.IsolatedAsyncioTestCase):
    def test_validation(self):
        for values in [dict(name=' ',idea='x'),dict(name='App',idea=''),dict(name='App',idea='x',startDate='2026-12-10',endDate='2026-12-01')]:
            with self.assertRaises(ValidationError): ProjectDraftRequest(**values)
        with self.assertRaises(ValidationError): ProjectDraftResponse(objective='x',scope='y',tasks=[])
    async def test_structured_generation(self):
        draft=ProjectDraftResponse(objective='Build an app',scope='Login and dashboard',tasks=[dict(title='Build login',category='Backend')])
        with patch('app.services.project_draft_service.openai_client.responses.parse',new_callable=AsyncMock) as parse:
            parse.return_value=SimpleNamespace(output_parsed=draft,usage=None)
            result=await generate_project_draft(ProjectDraftRequest(name='App',idea='Login dashboard'))
            self.assertEqual(result,draft)
            self.assertEqual(parse.call_args.kwargs['text_format'],ProjectDraftResponse)
    async def test_refusal_is_not_success(self):
        with patch('app.services.project_draft_service.openai_client.responses.parse',new_callable=AsyncMock) as parse:
            parse.return_value=SimpleNamespace(output_parsed=None,usage=None)
            from fastapi import HTTPException
            with self.assertRaises(HTTPException) as error:
                await generate_project_draft(ProjectDraftRequest(name='App',idea='Unique refusal case'))
            self.assertEqual(error.exception.status_code,502)
