from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_audit_log_service
from app.api.learning_roadmaps import ParentUser, Participant, TutorUser
from app.api.notifications import get_notification_service
from app.db.session import get_db
from app.repositories.class_sessions import ClassSessionRepository
from app.repositories.learning_roadmaps import RoadmapRepository
from app.schemas.class_sessions import (
    ClassSessionQuery,
    ConfirmedSession,
    DisputedSession,
    GeneratedSessions,
    ProposeReschedule,
    RecordDirectSession,
    RecordSession,
    RescheduleAccepted,
    RescheduleOutcome,
    RescheduleResult,
    ScheduleSession,
    SessionItem,
    SessionPage,
    SessionReason,
    SessionResult,
)
from app.schemas.common import ApiResponse
from app.services.audit_logs import AuditLogService
from app.services.class_sessions import ClassSessionService
from app.services.notifications import NotificationService

router = APIRouter(prefix="/api", tags=["Class Sessions"])


def get_class_session_service(
    db: Annotated[Session, Depends(get_db)],
    audit: Annotated[AuditLogService, Depends(get_audit_log_service)],
    notifications: Annotated[NotificationService, Depends(get_notification_service)],
) -> ClassSessionService:
    return ClassSessionService(
        RoadmapRepository(db), ClassSessionRepository(db), audit, notifications
    )


Service = Annotated[ClassSessionService, Depends(get_class_session_service)]


@router.get("/learning-roadmaps/{id}/sessions")
def list_class_sessions(
    id: UUID, query: Annotated[ClassSessionQuery, Query()], user: Participant, service: Service
) -> ApiResponse[SessionPage]:
    return ApiResponse[SessionPage].ok(service.list_for_roadmap(id, user, query))


@router.post("/learning-roadmaps/{id}/sessions/generate")
def generate_class_sessions(
    id: UUID, user: TutorUser, service: Service
) -> ApiResponse[GeneratedSessions]:
    return ApiResponse[GeneratedSessions].ok(service.generate(id, user))


@router.post("/learning-roadmaps/{id}/sessions/schedule", status_code=status.HTTP_201_CREATED)
def schedule_class_session(
    id: UUID, body: ScheduleSession, user: TutorUser, service: Service
) -> ApiResponse[SessionItem]:
    return ApiResponse[SessionItem].ok(service.schedule(id, user, body))


@router.post("/learning-roadmaps/{id}/sessions", status_code=status.HTTP_201_CREATED)
def record_class_session_directly(
    id: UUID, body: RecordDirectSession, user: TutorUser, service: Service
) -> ApiResponse[SessionItem]:
    return ApiResponse[SessionItem].ok(service.record_direct(id, user, body))


@router.post("/class-sessions/{id}/record")
def record_class_session(
    id: UUID, body: RecordSession, user: TutorUser, service: Service
) -> ApiResponse[SessionItem]:
    return ApiResponse[SessionItem].ok(service.record(id, user, body))


@router.post("/class-sessions/{id}/confirm")
def confirm_class_session(
    id: UUID, user: ParentUser, service: Service
) -> ApiResponse[ConfirmedSession]:
    return ApiResponse[ConfirmedSession].ok(service.confirm(id, user))


@router.post("/class-sessions/{id}/dispute")
def dispute_class_session(
    id: UUID, body: SessionReason, user: ParentUser, service: Service
) -> ApiResponse[DisputedSession]:
    return ApiResponse[DisputedSession].ok(service.dispute(id, user, body.reason))


@router.post("/class-sessions/{id}/cancel")
def cancel_class_session(id: UUID, user: TutorUser, service: Service) -> ApiResponse[SessionResult]:
    return ApiResponse[SessionResult].ok(service.cancel(id, user))


@router.post(
    "/class-sessions/{id}/reschedule-requests",
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_200_OK: {"model": ApiResponse[RescheduleOutcome]}},
)
def propose_reschedule(
    id: UUID, body: ProposeReschedule, response: Response, user: Participant, service: Service
) -> ApiResponse[RescheduleOutcome]:
    result = service.propose(id, user, body)
    if result.outcome == "SessionCancelled":
        response.status_code = status.HTTP_200_OK
    return ApiResponse[RescheduleOutcome].ok(result)


@router.post("/reschedule-requests/{id}/accept", response_model=ApiResponse[RescheduleAccepted])
def accept_reschedule(id: UUID, user: Participant, service: Service) -> ApiResponse:
    return ApiResponse.ok(service.respond(id, user, accept=True))


@router.post("/reschedule-requests/{id}/reject", response_model=ApiResponse[RescheduleResult])
def reject_reschedule(id: UUID, user: Participant, service: Service) -> ApiResponse:
    return ApiResponse.ok(service.respond(id, user, accept=False))
