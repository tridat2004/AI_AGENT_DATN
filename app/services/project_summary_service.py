from app.core.ai_cache import ai_response_cache, build_ai_cache_key
from app.core.config import settings
from app.core.openai_client import openai_client
from app.core.openai_errors import OpenAIOutputError, handle_openai_errors
from app.core.openai_usage import log_openai_usage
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


@handle_openai_errors
async def generate_project_summary(
    payload: ProjectSummaryRequest,
) -> ProjectSummaryResponse:
    cache_key = build_ai_cache_key(
        operation="project_summary",
        model=settings.openai_model,
        prompt=PROJECT_SUMMARY_PROMPT,
        payload=payload,
        response_model=ProjectSummaryResponse,
    )

    async def request_openai() -> ProjectSummaryResponse:
        response = await openai_client.responses.parse(
            model=settings.openai_model,
            input=[
                {"role": "system", "content": PROJECT_SUMMARY_PROMPT},
                {
                    "role": "user",
                    "content": payload.model_dump_json(exclude_none=True),
                },
            ],
            text_format=ProjectSummaryResponse,
            max_output_tokens=settings.openai_summary_max_output_tokens,
        )
        log_openai_usage("project_summary", response)

        result = response.output_parsed
        if result is None:
            raise OpenAIOutputError(
                "OpenAI did not return a valid project summary",
            )

        return result

    return await ai_response_cache.get_or_create(
        operation="project_summary",
        key=cache_key,
        factory=request_openai,
    )
