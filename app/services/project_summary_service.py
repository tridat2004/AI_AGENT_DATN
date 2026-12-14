from app.core.ai_cache import ai_response_cache, build_ai_cache_key
from app.core.config import settings
from app.core.ai_provider import generate_structured_response
from app.core.gemini_errors import handle_gemini_errors
from app.schemas.project_summary import (
    ProjectSummaryRequest,
    ProjectSummaryResponse,
)


PROJECT_SUMMARY_PROMPT = """
You are a project management summary analyst.
Read structured project data and return JSON matching the schema.

Rules:
- Be concise, practical, and project-manager friendly.
- projectHealth must be one of: good, medium, at_risk.
- topRisks: 0 to 5 items.
- recommendedActions: 1 to 5 items.
- Do not invent facts outside the payload.
""".strip()


@handle_gemini_errors
async def generate_project_summary(
    payload: ProjectSummaryRequest,
) -> ProjectSummaryResponse:
    cache_key = build_ai_cache_key(
        operation="project_summary",
        model=settings.active_model,
        prompt=PROJECT_SUMMARY_PROMPT,
        payload=payload,
        response_model=ProjectSummaryResponse,
    )

    async def request_gemini() -> ProjectSummaryResponse:
        return await generate_structured_response(
            operation="project_summary",
            system_instruction=PROJECT_SUMMARY_PROMPT,
            user_content=payload.model_dump_json(exclude_none=True),
            response_model=ProjectSummaryResponse,
            max_output_tokens=settings.gemini_summary_max_output_tokens,
        )

    return await ai_response_cache.get_or_create(
        operation="project_summary",
        key=cache_key,
        factory=request_gemini,
    )
