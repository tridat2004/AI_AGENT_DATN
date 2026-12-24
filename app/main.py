from hmac import compare_digest

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
load_dotenv()
from app.api.routes.health import router as health_router
from app.api.routes.recommend import router as recommend_router
from app.core.config import settings
from app.api.routes.project_summary import router as project_summary_router
from app.api.routes.project_risk import router as project_risk_router
_docs = {} if settings.app_env != 'production' else {'docs_url': None, 'redoc_url': None, 'openapi_url': None}
app = FastAPI(title=settings.app_name, version='1.0.0', **_docs)


@app.middleware('http')
async def require_service_key(request: Request, call_next):
    key = settings.service_key
    sent = request.headers.get('x-api-key', '')
    if key and request.url.path.startswith('/api/') and not compare_digest(sent.encode(), key.encode()):
        return JSONResponse({'detail': 'Invalid service key'}, status_code=401)
    return await call_next(request)


app.include_router(health_router)
app.include_router(recommend_router)
app.include_router(project_summary_router)
app.include_router(project_risk_router)
from app.api.routes.project_draft import router as project_draft_router
app.include_router(project_draft_router)

from app.api.routes.skill_import import router as skill_import_router
app.include_router(skill_import_router)
from app.api.routes.task_skills import router as task_skills_router
app.include_router(task_skills_router)
from app.api.routes.sprint_plan import router as sprint_plan_router
app.include_router(sprint_plan_router)
from app.api.routes.assignee import router as assignee_router
app.include_router(assignee_router)
