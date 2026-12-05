from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import require_roles
from app.api.notifications import get_notification_service
from app.api.parent_candidates import ParentCandidates
from app.core.constants import ROLE_PARENT, ROLE_TUTOR
from app.db.session import get_db
from app.repositories.audit_logs import AuditLogRepository
from app.repositories.conversations import ConversationRepository
from app.repositories.learning_roadmaps import RoadmapRepository
from app.repositories.recruitment import RecruitmentRepository
from app.repositories.tutor_applications import TutorApplicationRepository
from app.repositories.tutor_profiles import TutorProfileRepository
from app.repositories.violation_reports import ViolationReportRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ApiResponse
from app.schemas.parent_candidates import CandidateDetail
from app.schemas.tutor_applications import (
    ApplicationDetail,
    ApplicationPage,
    ApplicationQuery,
    ApplicationResult,
    ApplyRequest,
)
from app.services.notifications import NotificationService
from app.services.tutor_applications import TutorApplicationService

router = APIRouter(prefix="/api/tutor-applications", tags=["Tutor Applications"])
TutorUser = Annotated[CurrentUserResponse, Depends(require_roles(ROLE_TUTOR))]
ApplicationViewer = Annotated[CurrentUserResponse, Depends(require_roles(ROLE_PARENT, ROLE_TUTOR))]


def get_tutor_application_service(
    db: Annotated[Session, Depends(get_db)],
    notifications: Annotated[NotificationService, Depends(get_notification_service)],
) -> TutorApplicationService:
    return TutorApplicationService(
        TutorApplicationRepository(db),
        RecruitmentRepository(db),
        TutorProfileRepository(db),
        AuditLogRepository(db),
        notifications,
        ConversationRepository(db),
        ViolationReportRepository(db),
        RoadmapRepository(db),
    )


ApplicationService = Annotated[TutorApplicationService, Depends(get_tutor_application_service)]


@router.post("", status_code=status.HTTP_201_CREATED)
def apply(
    body: ApplyRequest, user: TutorUser, service: ApplicationService
) -> ApiResponse[ApplicationResult]:
    return ApiResponse[ApplicationResult].ok(service.apply(user.userId, body))


@router.get("/mine")
def list_my_applications(
    query: Annotated[ApplicationQuery, Query()], user: TutorUser, service: ApplicationService
) -> ApiResponse[ApplicationPage]:
    return ApiResponse[ApplicationPage].ok(service.list_mine(user.userId, query))


@router.get("/{id}")
def get_application(
    id: UUID, user: ApplicationViewer, service: ApplicationService, parent: ParentCandidates
) -> ApiResponse[CandidateDetail | ApplicationDetail]:
    if user.role == ROLE_PARENT:
        return ApiResponse[CandidateDetail | ApplicationDetail].ok(
            parent.get_detail(user.userId, id)
        )
    return ApiResponse[CandidateDetail | ApplicationDetail].ok(service.get_mine(user.userId, id))


@router.post("/{id}/withdraw")
def withdraw_application(
    id: UUID, user: TutorUser, service: ApplicationService
) -> ApiResponse[ApplicationResult]:
    return ApiResponse[ApplicationResult].ok(service.withdraw(user.userId, id))
