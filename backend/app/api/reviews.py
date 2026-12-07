from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_audit_log_service, require_roles
from app.api.notifications import get_notification_service
from app.core.constants import ROLE_ADMIN, ROLE_PARENT, ROLE_TUTOR
from app.db.session import get_db
from app.repositories.reputation import ReputationRepository
from app.repositories.reputation_flags import ReputationFlagRepository
from app.repositories.reviews import ReviewRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ApiResponse
from app.schemas.reviews import (
    CreateReviewRequest,
    HandleReputationFlagRequest,
    MyReputationResponse,
    ReplyReviewRequest,
    ReputationFlagItem,
    ReputationFlagPage,
    ReputationFlagQuery,
    ReputationFlagReviewPage,
    ReviewResponse,
    RoadmapReviewsResponse,
)
from app.schemas.tutor_search import PageQuery
from app.services.audit_logs import AuditLogService
from app.services.notifications import NotificationService
from app.services.reputation import ReputationService
from app.services.reputation_flags import ReputationFlagService
from app.services.reviews import ReviewService

router = APIRouter(prefix="/api", tags=["Reviews & Reputation"])

ParticipantUser = Annotated[CurrentUserResponse, Depends(require_roles(ROLE_TUTOR, ROLE_PARENT))]
AdminUser = Annotated[CurrentUserResponse, Depends(require_roles(ROLE_ADMIN))]


def get_reputation_service(db: Annotated[Session, Depends(get_db)]) -> ReputationService:
    return ReputationService(ReputationRepository(db))


def get_reputation_flag_service(
    db: Annotated[Session, Depends(get_db)],
    audit: Annotated[AuditLogService, Depends(get_audit_log_service)],
    notifications: Annotated[NotificationService, Depends(get_notification_service)],
) -> ReputationFlagService:
    return ReputationFlagService(ReputationFlagRepository(db), audit, notifications)


def get_review_service(
    db: Annotated[Session, Depends(get_db)],
    reputation: Annotated[ReputationService, Depends(get_reputation_service)],
    flags: Annotated[ReputationFlagService, Depends(get_reputation_flag_service)],
    audit: Annotated[AuditLogService, Depends(get_audit_log_service)],
    notifications: Annotated[NotificationService, Depends(get_notification_service)],
) -> ReviewService:
    return ReviewService(ReviewRepository(db), reputation, flags, audit, notifications)


Reviews = Annotated[ReviewService, Depends(get_review_service)]
Reputation = Annotated[ReputationService, Depends(get_reputation_service)]
Flags = Annotated[ReputationFlagService, Depends(get_reputation_flag_service)]


@router.get("/learning-roadmaps/{roadmap_id}/reviews")
def list_roadmap_reviews(
    roadmap_id: UUID,
    user: ParticipantUser,
    service: Reviews,
) -> ApiResponse[RoadmapReviewsResponse]:
    return ApiResponse[RoadmapReviewsResponse].ok(
        service.get_roadmap_reviews(user.userId, roadmap_id)
    )


@router.post("/learning-roadmaps/{roadmap_id}/reviews", status_code=status.HTTP_201_CREATED)
def create_roadmap_review(
    roadmap_id: UUID,
    body: CreateReviewRequest,
    user: ParticipantUser,
    service: Reviews,
) -> ApiResponse[ReviewResponse]:
    return ApiResponse[ReviewResponse].ok(
        service.create_review(user.userId, roadmap_id, body, reviewer_name=user.fullName)
    )


@router.post("/reviews/{review_id}/reply")
def reply_review(
    review_id: UUID,
    body: ReplyReviewRequest,
    user: ParticipantUser,
    service: Reviews,
) -> ApiResponse[ReviewResponse]:
    return ApiResponse[ReviewResponse].ok(
        service.reply_review(user.userId, review_id, reply=body.reply)
    )


@router.get("/reputation/me")
def get_my_reputation(
    user: ParticipantUser,
    service: Reputation,
) -> ApiResponse[MyReputationResponse]:
    return ApiResponse[MyReputationResponse].ok(
        service.get_my_reputation(user.userId, user.role)
    )


@router.get("/reputation-flags")
def list_reputation_flags(
    query: Annotated[ReputationFlagQuery, Query()],
    user: AdminUser,
    service: Flags,
) -> ApiResponse[ReputationFlagPage]:
    del user
    return ApiResponse[ReputationFlagPage].ok(service.list_flags(query))


@router.get("/reputation-flags/{flag_id}/reviews")
def list_flagged_tutor_reviews(
    flag_id: UUID,
    query: Annotated[PageQuery, Query()],
    user: AdminUser,
    service: Flags,
) -> ApiResponse[ReputationFlagReviewPage]:
    del user
    return ApiResponse[ReputationFlagReviewPage].ok(
        service.list_tutor_reviews(flag_id, page=query.page, page_size=query.pageSize)
    )


@router.post("/reputation-flags/{flag_id}/handle")
def handle_reputation_flag(
    flag_id: UUID,
    body: HandleReputationFlagRequest,
    user: AdminUser,
    service: Flags,
) -> ApiResponse[ReputationFlagItem]:
    return ApiResponse[ReputationFlagItem].ok(
        service.handle_flag(user.userId, flag_id, note=body.note)
    )
