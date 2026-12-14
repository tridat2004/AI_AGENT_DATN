from app.core.ai_cache import ai_response_cache, build_ai_cache_key
from app.core.config import settings
from app.core.ai_provider import generate_structured_response
from app.core.gemini_errors import handle_gemini_errors
from app.schemas.project_risk import (
    ProjectRiskSummaryRequest,
    ProjectRiskSummaryResponse,
    TaskRiskRequest,
    TaskRiskResponse,
)


PROJECT_RISK_PROMPT = """
You are a project risk analyst.
Read structured project data and return JSON matching the schema.

Rules:
- projectRiskLevel must be one of: good, medium, at_risk.
- topRisks: 0 to 5 concise items.
- overloadedMembers: 0 to 5 items.
- tasksNeedingAttention: 0 to 5 items.
- recommendedActions: 1 to 5 concise items.
- Do not invent facts outside the payload.
""".strip()

TASK_RISK_PROMPT = """
You are a task risk analyst.
Read structured task data and return JSON matching the schema.

Rules:
- taskRiskLevel must be one of: good, medium, at_risk.
- reasons: 1 to 5 concise items.
- shouldEscalatePriority must be true or false.
- suggestedPriorityCode must be low, medium, high, or null.
- suggestedNextAction must be concise and actionable.
- Do not invent facts outside the payload.
""".strip()


@handle_gemini_errors
async def generate_project_risk_summary(
    payload: ProjectRiskSummaryRequest,
) -> ProjectRiskSummaryResponse:
    cache_key = build_ai_cache_key(
        operation="project_risk_summary",
        model=settings.active_model,
        prompt=PROJECT_RISK_PROMPT,
        payload=payload,
        response_model=ProjectRiskSummaryResponse,
    )

    async def request_gemini() -> ProjectRiskSummaryResponse:
        return await generate_structured_response(
            operation="project_risk_summary",
            system_instruction=PROJECT_RISK_PROMPT,
            user_content=payload.model_dump_json(exclude_none=True),
            response_model=ProjectRiskSummaryResponse,
            max_output_tokens=settings.gemini_project_risk_max_output_tokens,
        )

    return await ai_response_cache.get_or_create(
        operation="project_risk_summary",
        key=cache_key,
        factory=request_gemini,
    )


@handle_gemini_errors
async def analyze_task_risk(
    payload: TaskRiskRequest,
) -> TaskRiskResponse:
    cache_key = build_ai_cache_key(
        operation="task_risk",
        model=settings.active_model,
        prompt=TASK_RISK_PROMPT,
        payload=payload,
        response_model=TaskRiskResponse,
    )

    async def request_gemini() -> TaskRiskResponse:
        return await generate_structured_response(
            operation="task_risk",
            system_instruction=TASK_RISK_PROMPT,
            user_content=payload.model_dump_json(exclude_none=True),
            response_model=TaskRiskResponse,
            max_output_tokens=settings.gemini_task_risk_max_output_tokens,
        )

    return await ai_response_cache.get_or_create(
        operation="task_risk",
        key=cache_key,
        factory=request_gemini,
    )
