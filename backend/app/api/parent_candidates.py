from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_audit_log_service, require_roles
from app.api.notifications import get_notification_service
from app.api.reviews import get_reputation_service
from app.api.tutor_avatars import get_avatar_urls
from app.core.constants import ROLE_PARENT
from app.db.session import get_db
from app.repositories.conversations import ConversationRepository
from app.repositories.parent_candidates import ParentCandidateRepository
from app.repositories.recruitment import RecruitmentRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ApiResponse
from app.schemas.parent_candidates import (
    CandidateDecision,
    CandidatePage,
    CandidateQuery,
    TrialInvitation,
)
from app.schemas.tutor_applications import ApplicationResult
from app.services.audit_logs import AuditLogService
from app.services.notifications import NotificationService
from app.services.parent_candidates import ParentCandidateService
from app.services.reputation import ReputationService
from app.services.tutor_avatars import TutorAvatarUrls

router = APIRouter(prefix="/api", tags=["Parent Candidates"])
ParentUser = Annotated[CurrentUserResponse, Depends(require_roles(ROLE_PARENT))]


def get_parent_candidate_service(
    db: Annotated[Session, Depends(get_db)],
    audit: Annotated[AuditLogService, Depends(get_audit_log_service)],
    notifications: Annotated[NotificationService, Depends(get_notification_service)],
    reputation: Annotated[ReputationService, Depends(get_reputation_service)],
    avatars: Annotated[TutorAvatarUrls, Depends(get_avatar_urls)],
) -> ParentCandidateService:
    return ParentCandidateService(
        ParentCandidateRepository(db),
        RecruitmentRepository(db),
        audit,
        notifications,
        ConversationRepository(db),
        reputation,
        avatars,
    )


ParentCandidates = Annotated[ParentCandidateService, Depends(get_parent_candidate_service)]


@router.get("/tutor-requests/{id}/applications")
def list_candidates(
    id: UUID,
    query: Annotated[CandidateQuery, Query()],
    user: ParentUser,
    service: ParentCandidates,
) -> ApiResponse[CandidatePage]:
    return ApiResponse[CandidatePage].ok(service.list_candidates(user.userId, id, query))


@router.post("/tutor-applications/{id}/reject")
def reject_candidate(
    id: UUID, user: ParentUser, service: ParentCandidates, body: CandidateDecision | None = None
) -> ApiResponse[ApplicationResult]:
    return ApiResponse[ApplicationResult].ok(
        service.reject(user.userId, id, body.reason if body else None)
    )


@router.post("/tutor-applications/{id}/invite-trial")
def invite_candidate(
    id: UUID, body: TrialInvitation, user: ParentUser, service: ParentCandidates
) -> ApiResponse[ApplicationResult]:
    return ApiResponse[ApplicationResult].ok(service.invite(user.userId, id, body))


@router.post("/tutor-applications/{id}/hire")
def hire_candidate(
    id: UUID, user: ParentUser, service: ParentCandidates
) -> ApiResponse[ApplicationResult]:
    return ApiResponse[ApplicationResult].ok(service.hire(user.userId, id))


@router.post("/tutor-applications/{id}/not-hire")
def not_hire_candidate(
    id: UUID, user: ParentUser, service: ParentCandidates, body: CandidateDecision | None = None
) -> ApiResponse[ApplicationResult]:
    return ApiResponse[ApplicationResult].ok(
        service.not_hire(user.userId, id, body.reason if body else None)
    )
