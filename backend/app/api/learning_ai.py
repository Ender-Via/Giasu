from functools import lru_cache
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.learning_roadmaps import TutorUser
from app.core.config import get_settings
from app.db.session import get_db
from app.repositories.learning_roadmaps import RoadmapRepository
from app.repositories.progress_reports import ProgressReportRepository
from app.repositories.tutor_applications import TutorApplicationRepository
from app.schemas.common import ApiResponse
from app.schemas.learning_ai import CommentSuggestion, RoadmapAIRequest, RoadmapSuggestion
from app.schemas.progress_reports import ReportPeriod
from app.services.learning_ai import LearningAIService
from app.services.openrouter import OpenRouter

router = APIRouter(prefix="/api/learning-roadmaps", tags=["Learning AI"])


@lru_cache
def get_openrouter() -> OpenRouter:
    return OpenRouter(get_settings())


def get_learning_ai(
    db: Annotated[Session, Depends(get_db)], ai: Annotated[OpenRouter, Depends(get_openrouter)]
) -> LearningAIService:
    return LearningAIService(
        TutorApplicationRepository(db), RoadmapRepository(db), ProgressReportRepository(db), ai
    )


Service = Annotated[LearningAIService, Depends(get_learning_ai)]


@router.post("/suggest")
def suggest_plan(
    body: RoadmapAIRequest, user: TutorUser, service: Service
) -> ApiResponse[RoadmapSuggestion]:
    return ApiResponse[RoadmapSuggestion].ok(service.plan(user.userId, body))


@router.post("/{roadmap_id}/progress-reports/suggest-comment")
def suggest_comment(
    roadmap_id: UUID, body: ReportPeriod, user: TutorUser, service: Service
) -> ApiResponse[CommentSuggestion]:
    return ApiResponse[CommentSuggestion].ok(service.comment(user.userId, roadmap_id, body))
