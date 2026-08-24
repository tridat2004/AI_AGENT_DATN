from app.core.ai_cache import ai_response_cache, build_ai_cache_key
from app.core.config import settings
from app.core.openai_client import openai_client
from app.core.openai_errors import OpenAIOutputError, handle_openai_errors
from app.core.openai_usage import log_openai_usage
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


@handle_openai_errors
async def generate_project_risk_summary(
    payload: ProjectRiskSummaryRequest,
) -> ProjectRiskSummaryResponse:
    cache_key = build_ai_cache_key(
        operation="project_risk_summary",
        model=settings.openai_model,
        prompt=PROJECT_RISK_PROMPT,
        payload=payload,
        response_model=ProjectRiskSummaryResponse,
    )

    async def request_openai() -> ProjectRiskSummaryResponse:
        response = await openai_client.responses.parse(
            model=settings.openai_model,
            input=[
                {"role": "system", "content": PROJECT_RISK_PROMPT},
                {
                    "role": "user",
                    "content": payload.model_dump_json(exclude_none=True),
                },
            ],
            text_format=ProjectRiskSummaryResponse,
            max_output_tokens=settings.openai_project_risk_max_output_tokens,
        )
        log_openai_usage("project_risk_summary", response)

        result = response.output_parsed
        if result is None:
            raise OpenAIOutputError(
                "OpenAI did not return a valid project risk summary",
            )

        return result

    return await ai_response_cache.get_or_create(
        operation="project_risk_summary",
        key=cache_key,
        factory=request_openai,
    )


@handle_openai_errors
async def analyze_task_risk(
    payload: TaskRiskRequest,
) -> TaskRiskResponse:
    cache_key = build_ai_cache_key(
        operation="task_risk",
        model=settings.openai_model,
        prompt=TASK_RISK_PROMPT,
        payload=payload,
        response_model=TaskRiskResponse,
    )

    async def request_openai() -> TaskRiskResponse:
        response = await openai_client.responses.parse(
            model=settings.openai_model,
            input=[
                {"role": "system", "content": TASK_RISK_PROMPT},
                {
                    "role": "user",
                    "content": payload.model_dump_json(exclude_none=True),
                },
            ],
            text_format=TaskRiskResponse,
            max_output_tokens=settings.openai_task_risk_max_output_tokens,
        )
        log_openai_usage("task_risk", response)

        result = response.output_parsed
        if result is None:
            raise OpenAIOutputError(
                "OpenAI did not return a valid task risk analysis",
            )

        return result

    return await ai_response_cache.get_or_create(
        operation="task_risk",
        key=cache_key,
        factory=request_openai,
    )
