from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.learning_roadmaps import Participant, TutorUser
from app.api.notifications import get_notification_service
from app.db.session import get_db
from app.repositories.progress_reports import ProgressReportRepository
from app.schemas.common import ApiResponse
from app.schemas.progress_reports import (
    ProgressReportCreateRequest,
    ProgressReportItemResponse,
    ProgressReportPageResponse,
    ProgressReportQuery,
)
from app.services.notifications import NotificationService
from app.services.progress_reports import ProgressReportService

router = APIRouter(tags=["Progress Reports"])


def get_progress_report_service(
    db: Annotated[Session, Depends(get_db)],
    notifications: Annotated[NotificationService, Depends(get_notification_service)],
) -> ProgressReportService:
    return ProgressReportService(ProgressReportRepository(db), notifications)


Service = Annotated[ProgressReportService, Depends(get_progress_report_service)]


@router.get(
    "/api/learning-roadmaps/{roadmap_id}/progress-reports",
    response_model=ApiResponse[ProgressReportPageResponse],
)
def list_progress_reports(
    roadmap_id: UUID,
    query: Annotated[ProgressReportQuery, Query()],
    current_user: Participant,
    service: Service,
) -> ApiResponse[ProgressReportPageResponse]:
    result = service.list_reports(current_user.userId, roadmap_id, query)
    return ApiResponse[ProgressReportPageResponse].ok(result)


@router.post(
    "/api/learning-roadmaps/{roadmap_id}/progress-reports",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[ProgressReportItemResponse],
)
def create_progress_report(
    roadmap_id: UUID,
    body: ProgressReportCreateRequest,
    current_user: TutorUser,
    service: Service,
) -> ApiResponse[ProgressReportItemResponse]:
    result = service.create_manual_report(current_user.userId, roadmap_id, body)
    return ApiResponse[ProgressReportItemResponse].ok(result)
