from fastapi import APIRouter

from app.schemas.project_summary import (
    ProjectSummaryRequest,
    ProjectSummaryResponse,
)
from app.services.project_summary_service import (
    generate_project_summary,
)

router = APIRouter(
    prefix="/api/v1",
    tags=["Project Summary"],
)


@router.post(
    "/project-summary",
    response_model=ProjectSummaryResponse,
)
async def project_summary(
    payload: ProjectSummaryRequest,
):
    return await generate_project_summary(payload)