from fastapi import FastAPI
from dotenv import load_dotenv
load_dotenv()
from app.api.routes.health import router as health_router
from app.api.routes.recommend import router as recommend_router
from app.core.config import settings
from app.api.routes.project_summary import router as project_summary_router
from app.api.routes.project_risk import router as project_risk_router
app = FastAPI(title=settings.app_name, version='1.0.0')
app.include_router(health_router)
app.include_router(recommend_router)
app.include_router(project_summary_router)
app.include_router(project_risk_router)