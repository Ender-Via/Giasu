from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_audit_log_service, require_roles
from app.api.notifications import get_notification_service
from app.api.reviews import get_reputation_service
from app.api.tutor_avatars import get_avatar_urls
from app.core.constants import ROLE_PARENT, ROLE_TUTOR
from app.db.session import get_db
from app.repositories.class_sessions import ClassSessionRepository
from app.repositories.learning_roadmaps import RoadmapRepository
from app.repositories.tutor_applications import TutorApplicationRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ApiResponse
from app.schemas.learning_roadmaps import (
    CreateRoadmapRequest,
    PlanCompletion,
    PlanItem,
    RoadmapDetail,
    RoadmapEndResult,
    RoadmapFeedback,
    RoadmapPage,
    RoadmapQuery,
    RoadmapResult,
    RoadmapWriteRequest,
)
from app.services.audit_logs import AuditLogService
from app.services.learning_roadmaps import RoadmapService
from app.services.notifications import NotificationService
from app.services.reputation import ReputationService
from app.services.tutor_avatars import TutorAvatarUrls

router = APIRouter(prefix="/api/learning-roadmaps", tags=["Learning Roadmaps"])
Participant = Annotated[CurrentUserResponse, Depends(require_roles(ROLE_TUTOR, ROLE_PARENT))]
TutorUser = Annotated[CurrentUserResponse, Depends(require_roles(ROLE_TUTOR))]
ParentUser = Annotated[CurrentUserResponse, Depends(require_roles(ROLE_PARENT))]


def get_roadmap_service(
    db: Annotated[Session, Depends(get_db)],
    audit: Annotated[AuditLogService, Depends(get_audit_log_service)],
    notifications: Annotated[NotificationService, Depends(get_notification_service)],
    reputation: Annotated[ReputationService, Depends(get_reputation_service)],
    avatars: Annotated[TutorAvatarUrls, Depends(get_avatar_urls)],
) -> RoadmapService:
    return RoadmapService(
        RoadmapRepository(db),
        TutorApplicationRepository(db),
        audit,
        notifications,
        ClassSessionRepository(db),
        reputation,
        avatars,
    )


Service = Annotated[RoadmapService, Depends(get_roadmap_service)]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_roadmap(
    body: CreateRoadmapRequest, user: TutorUser, service: Service
) -> ApiResponse[RoadmapResult]:
    return ApiResponse[RoadmapResult].ok(service.create(user.userId, body))


@router.get("/mine")
def list_my_roadmaps(
    query: Annotated[RoadmapQuery, Query()], user: Participant, service: Service
) -> ApiResponse[RoadmapPage]:
    result = service.list_mine(user.userId, query, is_tutor=user.role == ROLE_TUTOR)
    return ApiResponse[RoadmapPage].ok(result)


@router.get("/{id}")
def get_roadmap(id: UUID, user: Participant, service: Service) -> ApiResponse[RoadmapDetail]:
    result = service.get_detail(user.userId, id, is_tutor=user.role == ROLE_TUTOR)
    return ApiResponse[RoadmapDetail].ok(result)


@router.put("/{id}")
def update_roadmap(
    id: UUID, body: RoadmapWriteRequest, user: TutorUser, service: Service
) -> ApiResponse[RoadmapResult]:
    return ApiResponse[RoadmapResult].ok(service.update(user.userId, id, body))


@router.post("/{id}/submit")
def submit_roadmap(id: UUID, user: TutorUser, service: Service) -> ApiResponse[RoadmapResult]:
    return ApiResponse[RoadmapResult].ok(service.submit(user.userId, id))


@router.post("/{id}/approve")
def approve_roadmap(id: UUID, user: ParentUser, service: Service) -> ApiResponse[RoadmapResult]:
    return ApiResponse[RoadmapResult].ok(service.approve(user.userId, id))


@router.post("/{id}/request-changes")
def request_roadmap_changes(
    id: UUID, body: RoadmapFeedback, user: ParentUser, service: Service
) -> ApiResponse[RoadmapResult]:
    return ApiResponse[RoadmapResult].ok(service.request_changes(user.userId, id, body.feedback))


@router.put("/{id}/plan-items/{itemId}/completion")
def set_plan_item_completion(
    id: UUID, itemId: UUID, body: PlanCompletion, user: TutorUser, service: Service
) -> ApiResponse[PlanItem]:
    return ApiResponse[PlanItem].ok(service.set_completion(user.userId, id, itemId, body.isDone))


@router.post("/{id}/end")
def end_roadmap(
    id: UUID, user: Participant, service: Service
) -> ApiResponse[RoadmapEndResult]:
    return ApiResponse[RoadmapEndResult].ok(
        service.end(user.userId, id, is_tutor=user.role == ROLE_TUTOR)
    )
