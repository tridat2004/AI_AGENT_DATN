from fastapi import APIRouter

from app.schemas.assignment import RecommendRequest, RecommendResponse
from app.services.scoring import build_recommendation

router = APIRouter(prefix="/api/v1", tags=["AI Recommend"])

@router.post("/recommend", response_model=RecommendResponse)
def recommend(payload: RecommendRequest):
    return build_recommendation(payload)