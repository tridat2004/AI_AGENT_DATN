from fastapi import APIRouter

from app.schemas.project_risk import (
    ProjectRiskSummaryRequest,
    ProjectRiskSummaryResponse,
    TaskRiskRequest,
    TaskRiskResponse,
)
from app.services.project_risk_service import (
    analyze_task_risk,
    generate_project_risk_summary,
)

router = APIRouter(prefix="/api/v1", tags=["Project Risk"])


@router.post(
    "/project-risk-summary",
    response_model=ProjectRiskSummaryResponse,
)
async def project_risk_summary(
    payload: ProjectRiskSummaryRequest,
) -> ProjectRiskSummaryResponse:
    return await generate_project_risk_summary(payload)


@router.post("/task-risk", response_model=TaskRiskResponse)
async def task_risk(payload: TaskRiskRequest) -> TaskRiskResponse:
    return await analyze_task_risk(payload)
