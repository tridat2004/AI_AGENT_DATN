from fastapi import APIRouter
from app.schemas.project_draft import ProjectDraftRequest, ProjectDraftResponse
from app.services.project_draft_service import generate_project_draft

router = APIRouter(prefix='/api/v1', tags=['Project Draft'])

@router.post('/project-draft', response_model=ProjectDraftResponse)
async def project_draft(payload: ProjectDraftRequest) -> ProjectDraftResponse:
    return await generate_project_draft(payload)
