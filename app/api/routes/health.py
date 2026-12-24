from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(tags=['health'])

@router.get('/health')
def health() -> dict:
    return {'status': 'ok', 'service': 'ai-assignment-agent', 'provider': settings.llm_provider, 'model': settings.active_model,
            'fallbackModels': settings.gemini_models[1:] if settings.llm_provider == 'gemini' else []}
