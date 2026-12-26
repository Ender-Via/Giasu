from datetime import datetime, timedelta
from uuid import UUID

from app.core.clock import VIETNAM_TIMEZONE, as_utc, as_utc_or_none, utc_now
from app.core.constants import ROLE_TUTOR, NotificationType
from app.db.models import ClassSession, LearningRoadmap, RescheduleRequest
from app.repositories.class_sessions import ClassSessionRepository
from app.repositories.learning_roadmaps import RoadmapRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.class_sessions import (
    ClassSessionQuery,
    ConfirmedSession,
    DisputedSession,
    GeneratedSessions,
    ProposeReschedule,
    RecordDirectSession,
    RecordSession,
    RescheduleAccepted,
    RescheduleItem,
    RescheduleOutcome,
    RescheduleResult,
    ScheduleSession,
    SessionItem,
    SessionPage,
    SessionResult,
    SessionStatus,
)
from app.services.audit_logs import AuditLogService
from app.services.errors import ConflictError, ForbiddenError, InvalidInputError, NotFoundError
from app.services.notifications import NotificationService
from app.services.session_scheduling import generate_session_window

NOT_FOUND = "Không tìm thấy buổi học."
ROADMAP_NOT_FOUND = "Không tìm thấy lộ trình."
REQUEST_NOT_FOUND = "Không tìm thấy đề nghị đổi lịch."
ACTIVE_REQUIRED = "Chỉ thao tác buổi học cho lộ trình đang học."
RECORD_REQUIRED = "Chỉ ghi nhận được buổi học ở trạng thái Đã lên lịch."
CONFIRM_REQUIRED = "Chỉ xác nhận được buổi học đang chờ xác nhận hoặc đang khiếu nại."
DISPUTE_REQUIRED = "Chỉ khiếu nại được buổi học đang chờ xác nhận."
CANCEL_REQUIRED = "Chỉ hủy được buổi học đang khiếu nại."
RESCHEDULE_REQUIRED = "Chỉ đổi lịch được buổi học Đã lên lịch của lộ trình đang học."
REQUEST_PROCESSED = "Đề nghị đổi lịch đã được xử lý trước đó."
SESSION_OVERLAP = "Khung giờ này trùng với một buổi học khác của lộ trình."
PROPOSED_OVERLAP = "Khung giờ đề xuất trùng với một buổi học khác của lộ trình."
PROPOSED_FUTURE = "Giờ bắt đầu đề xuất (proposedStartAtUtc) phải ở tương lai."
DATE_OUT_OF_RANGE = "Ngày theo giờ Việt Nam phải nằm trong thời gian của lộ trình."
MIN_RESCHEDULE_NOTICE = timedelta(hours=2)


def _session_item(
    session: ClassSession, roadmap: LearningRoadmap, user: CurrentUserResponse, now: datetime
) -> SessionItem:
    is_tutor = user.role == ROLE_TUTOR
    is_scheduled = session.status == "Scheduled"
    is_active = roadmap.status == "Active"
    ended = as_utc(session.scheduled_end_at) <= now
    return SessionItem(
        id=session.id,
        roadmapId=session.roadmap_id,
        scheduledStartAtUtc=as_utc(session.scheduled_start_at),
        scheduledEndAtUtc=as_utc(session.scheduled_end_at),
        status=session.status,
        taughtContent=session.taught_content,
        homework=session.homework,
        understandingLevel=session.understanding_level,
        tutorNote=session.tutor_note,
        recordedAtUtc=as_utc_or_none(session.recorded_at),
        confirmedAtUtc=as_utc_or_none(session.confirmed_at),
        disputeReason=session.dispute_reason,
        canRecord=is_tutor and is_active and is_scheduled and ended,
        canConfirm=not is_tutor and session.status in ("PendingConfirm", "Disputed"),
        canDispute=not is_tutor and session.status == "PendingConfirm",
        canCancel=is_tutor and session.status == "Disputed",
        myRescheduleCount=sum(r.requested_by == user.userId for r in session.reschedule_requests),
        rescheduleRequests=[
            _request_item(
                request,
                can_respond=(
                    is_active
                    and is_scheduled
                    and request.status == "Pending"
                    and request.requested_by != user.userId
                ),
            )
            for request in session.reschedule_requests
        ],
    )


def _request_item(request: RescheduleRequest, *, can_respond: bool) -> RescheduleItem:
    return RescheduleItem(
        id=request.id,
        requestedBy=request.requested_by,
        proposedStartAtUtc=as_utc(request.proposed_start_at),
        proposedEndAtUtc=as_utc(request.proposed_end_at),
        reason=request.reason,
        status=request.status,
        createdAtUtc=as_utc(request.created_at),
        respondedAtUtc=as_utc_or_none(request.responded_at),
        canRespond=can_respond,
    )


def _check_roadmap_date(
    roadmap: LearningRoadmap, start: datetime, *, enforce_end: bool = True
) -> None:
    day = start.astimezone(VIETNAM_TIMEZONE).date()
    if day < roadmap.start_date or (
        enforce_end and roadmap.end_date is not None and day > roadmap.end_date
    ):
        raise InvalidInputError(errors=[DATE_OUT_OF_RANGE])


def _recorded_fields(body: RecordSession, now: datetime) -> dict[str, object]:
    return {
        "taught_content": body.taughtContent,
        "homework": body.homework,
        "understanding_level": body.understandingLevel,
        "tutor_note": body.tutorNote,
        "recorded_at": now,
    }


class ClassSessionService:
    def __init__(
        self,
        roadmaps: RoadmapRepository,
        sessions: ClassSessionRepository,
        audit: AuditLogService,
        notifications: NotificationService,
    ) -> None:
        self.roadmaps = roadmaps
        self.sessions = sessions
        self.audit = audit
        self.notifications = notifications

    def list_for_roadmap(
        self, roadmap_id: UUID, user: CurrentUserResponse, query: ClassSessionQuery
    ) -> SessionPage:
        roadmap = self.roadmaps.get_participant_header(
            roadmap_id, user.userId, is_tutor=user.role == ROLE_TUTOR
        )
        if roadmap is None:
            raise NotFoundError(ROADMAP_NOT_FOUND)
        rows, total = self.sessions.list_for_roadmap(roadmap_id, query)
        now = utc_now()
        return SessionPage(
            summary=self.sessions.summary_for_roadmap(roadmap_id),
            items=[_session_item(session, roadmap, user, now) for session in rows],
            page=query.page,
            pageSize=query.pageSize,
            totalCount=total,
        )

    def generate(self, roadmap_id: UUID, user: CurrentUserResponse) -> GeneratedSessions:
        roadmap = self._get_roadmap(roadmap_id, user, lock=True)
        self._require_active(roadmap)
        count = generate_session_window(roadmap, self.sessions, self.audit, user.userId, utc_now())
        self.sessions.commit()
        return GeneratedSessions(createdCount=count)

    def schedule(
        self, roadmap_id: UUID, user: CurrentUserResponse, body: ScheduleSession
    ) -> SessionItem:
        roadmap = self._get_roadmap(roadmap_id, user, lock=True)
        self._require_active(roadmap)
        now = utc_now()
        if body.scheduledStartAtUtc <= now:
            raise InvalidInputError(errors=["Giờ bắt đầu (scheduledStartAtUtc) phải ở tương lai."])
        _check_roadmap_date(roadmap, body.scheduledStartAtUtc)
        return self._create_session(roadmap, user, body, now)

    def record_direct(
        self, roadmap_id: UUID, user: CurrentUserResponse, body: RecordDirectSession
    ) -> SessionItem:
        roadmap = self._get_roadmap(roadmap_id, user, lock=True)
        self._require_active(roadmap)
        now = utc_now()
        if body.scheduledEndAtUtc > now:
            raise InvalidInputError(
                message="Không thể ghi nhận buổi học ở tương lai.",
                errors=["Giờ kết thúc (scheduledEndAtUtc) phải ở hiện tại hoặc quá khứ."],
            )
        _check_roadmap_date(roadmap, body.scheduledStartAtUtc, enforce_end=False)
        return self._create_session(roadmap, user, body, now)

    def record(
        self, session_id: UUID, user: CurrentUserResponse, body: RecordSession
    ) -> SessionItem:
        roadmap, session = self._lock_session(session_id, user)
        self._require_active(roadmap)
        if session.status != "Scheduled":
            raise ConflictError(RECORD_REQUIRED)
        now = utc_now()
        if as_utc(session.scheduled_end_at) > now:
            raise ConflictError("Buổi học chưa kết thúc, chưa thể ghi nhận.")
        self._transition(
            session,
            user.userId,
            "PendingConfirm",
            "Record",
            now,
            RECORD_REQUIRED,
            **_recorded_fields(body, now),
        )
        result = _session_item(session, roadmap, user, now)
        self._commit_and_notify(roadmap, user, "Gia sư đã ghi nhận buổi học. Vui lòng xác nhận.")
        return result

    def confirm(self, session_id: UUID, user: CurrentUserResponse) -> ConfirmedSession:
        roadmap, session = self._lock_session(session_id, user)
        if session.status not in ("PendingConfirm", "Disputed"):
            raise ConflictError(CONFIRM_REQUIRED)
        now = utc_now()
        self._transition(
            session,
            user.userId,
            "Completed",
            "Confirm",
            now,
            CONFIRM_REQUIRED,
            confirmed_at=now,
            dispute_reason=None,
        )
        self._commit_and_notify(roadmap, user, "Phụ huynh đã xác nhận buổi học.")
        return ConfirmedSession(id=session_id, status="Completed", confirmedAtUtc=now)

    def dispute(self, session_id: UUID, user: CurrentUserResponse, reason: str) -> DisputedSession:
        roadmap, session = self._lock_session(session_id, user)
        if session.status != "PendingConfirm":
            raise ConflictError(DISPUTE_REQUIRED)
        self._transition(
            session,
            user.userId,
            "Disputed",
            "Dispute",
            utc_now(),
            DISPUTE_REQUIRED,
            dispute_reason=reason,
        )
        self._commit_and_notify(roadmap, user, "Phụ huynh đã khiếu nại buổi học.")
        return DisputedSession(id=session_id, status="Disputed", disputeReason=reason)

    def cancel(self, session_id: UUID, user: CurrentUserResponse) -> SessionResult:
        roadmap, session = self._lock_session(session_id, user)
        if session.status != "Disputed":
            raise ConflictError(CANCEL_REQUIRED)
        self._transition(session, user.userId, "Cancelled", "Cancel", utc_now(), CANCEL_REQUIRED)
        self._commit_and_notify(roadmap, user, "Gia sư đã hủy buổi học đang khiếu nại.")
        return SessionResult(id=session_id, status="Cancelled")

    def propose(
        self, session_id: UUID, user: CurrentUserResponse, body: ProposeReschedule
    ) -> RescheduleOutcome:
        roadmap, session = self._lock_session(session_id, user)
        now = utc_now()
        if body.proposedStartAtUtc <= now:
            raise InvalidInputError(errors=[PROPOSED_FUTURE])
        _check_roadmap_date(roadmap, body.proposedStartAtUtc)
        if roadmap.status != "Active" or session.status != "Scheduled":
            raise ConflictError(RESCHEDULE_REQUIRED)
        requests = session.reschedule_requests
        if any(request.status == "Pending" for request in requests):
            raise ConflictError("Buổi học đang có đề nghị đổi lịch chờ phản hồi.")
        if as_utc(session.scheduled_start_at) - now < MIN_RESCHEDULE_NOTICE:
            raise ConflictError("Chỉ đề nghị đổi lịch trước giờ học ít nhất 2 giờ.")
        self._check_overlap(
            roadmap.id,
            body.proposedStartAtUtc,
            body.proposedEndAtUtc,
            rescheduling_session_id=session.id,
        )
        if any(request.requested_by == user.userId for request in requests):
            self._transition(
                session,
                user.userId,
                "Cancelled",
                "CancelAfterRescheduleLimit",
                now,
                RESCHEDULE_REQUIRED,
            )
            self._commit_and_notify(
                roadmap, user, "Buổi học đã hủy vì yêu cầu đổi lịch lần thứ hai."
            )
            return RescheduleOutcome(
                outcome="SessionCancelled", sessionStatus="Cancelled", request=None
            )

        request = RescheduleRequest(
            session_id=session_id,
            requested_by=user.userId,
            proposed_start_at=body.proposedStartAtUtc,
            proposed_end_at=body.proposedEndAtUtc,
            reason=body.reason,
            status="Pending",
            created_at=now,
        )
        self.sessions.add_request(request)
        self.audit.record_transition(
            actor_id=user.userId,
            entity="RescheduleRequest",
            entity_id=request.id,
            action="Propose",
            from_status=None,
            to_status="Pending",
            created_at=now,
        )
        result = _request_item(request, can_respond=False)
        self._commit_and_notify(roadmap, user, "Bạn có đề nghị đổi lịch buổi học cần phản hồi.")
        return RescheduleOutcome(outcome="Pending", sessionStatus="Scheduled", request=result)

    def respond(
        self, request_id: UUID, user: CurrentUserResponse, *, accept: bool
    ) -> RescheduleAccepted | RescheduleResult:
        session_id = self.sessions.get_request_session_id(request_id)
        if session_id is None:
            raise NotFoundError(REQUEST_NOT_FOUND)
        roadmap, session = self._lock_session(session_id, user, missing=REQUEST_NOT_FOUND)
        request = next(
            (item for item in session.reschedule_requests if item.id == request_id), None
        )
        if request is None:
            raise NotFoundError(REQUEST_NOT_FOUND)
        if request.requested_by == user.userId:
            raise ForbiddenError("Chỉ bên còn lại mới có quyền phản hồi đề nghị đổi lịch.")
        if (
            request.status != "Pending"
            or session.status != "Scheduled"
            or roadmap.status != "Active"
        ):
            raise ConflictError(REQUEST_PROCESSED)

        now = utc_now()
        new_status = "Accepted" if accept else "Rejected"
        if accept:
            start = as_utc(request.proposed_start_at)
            end = as_utc(request.proposed_end_at)
            if start <= now:
                raise ConflictError(PROPOSED_FUTURE)
            self._check_overlap(roadmap.id, start, end, rescheduling_session_id=session.id)
            if not self.sessions.transition(
                session.id,
                "Scheduled",
                "Scheduled",
                now,
                scheduled_start_at=start,
                scheduled_end_at=end,
                reminder_sent_at=None,
            ):
                raise ConflictError(REQUEST_PROCESSED)
            result = RescheduleAccepted(
                id=request_id,
                status="Accepted",
                sessionStatus="Scheduled",
                scheduledStartAtUtc=start,
                scheduledEndAtUtc=end,
            )
        else:
            result = RescheduleResult(id=request_id, status="Rejected", sessionStatus="Scheduled")
        if not self.sessions.respond(request_id, new_status, now):
            raise ConflictError(REQUEST_PROCESSED)
        self.audit.record_transition(
            actor_id=user.userId,
            entity="RescheduleRequest",
            entity_id=request_id,
            action="Accept" if accept else "Reject",
            from_status="Pending",
            to_status=new_status,
            created_at=now,
        )
        self._commit_and_notify(
            roadmap,
            user,
            "Đề nghị đổi lịch buổi học đã được chấp nhận."
            if accept
            else "Đề nghị đổi lịch buổi học đã bị từ chối.",
        )
        return result

    def _create_session(
        self,
        roadmap: LearningRoadmap,
        user: CurrentUserResponse,
        body: ScheduleSession,
        now: datetime,
    ) -> SessionItem:
        start, end = body.scheduledStartAtUtc, body.scheduledEndAtUtc
        self._check_overlap(roadmap.id, start, end)
        status = "PendingConfirm" if isinstance(body, RecordDirectSession) else "Scheduled"
        fields = _recorded_fields(body, now) if isinstance(body, RecordDirectSession) else {}
        session = ClassSession(
            roadmap_id=roadmap.id,
            scheduled_start_at=start,
            scheduled_end_at=end,
            status=status,
            created_at=now,
            updated_at=now,
            **fields,
        )
        self.sessions.add_many([session])
        self.audit.record_transition(
            actor_id=user.userId,
            entity="ClassSession",
            entity_id=session.id,
            action="RecordDirect" if status == "PendingConfirm" else "Schedule",
            from_status=None,
            to_status=status,
            created_at=now,
        )
        result = _session_item(session, roadmap, user, now)
        if status == "PendingConfirm":
            self._commit_and_notify(
                roadmap, user, "Gia sư đã ghi nhận buổi học. Vui lòng xác nhận."
            )
        else:
            self.sessions.commit()
        return result

    def _get_roadmap(
        self,
        roadmap_id: UUID,
        user: CurrentUserResponse,
        *,
        lock: bool = False,
        missing: str = ROADMAP_NOT_FOUND,
    ) -> LearningRoadmap:
        roadmap = self.roadmaps.get_for_participant(
            roadmap_id,
            user.userId,
            is_tutor=user.role == ROLE_TUTOR,
            for_update=lock,
        )
        if roadmap is None:
            raise NotFoundError(missing)
        return roadmap

    def _lock_session(
        self, session_id: UUID, user: CurrentUserResponse, *, missing: str = NOT_FOUND
    ) -> tuple[LearningRoadmap, ClassSession]:
        roadmap_id = self.sessions.get_roadmap_id(session_id)
        if roadmap_id is None:
            raise NotFoundError(missing)
        # Các thao tác ghi lấy khóa lộ trình trước để kiểm tra giao nhau trong cùng transaction.
        roadmap = self._get_roadmap(roadmap_id, user, lock=True, missing=missing)
        session = self.sessions.lock(session_id)
        if session is None:
            raise NotFoundError(missing)
        return roadmap, session

    @staticmethod
    def _require_active(roadmap: LearningRoadmap) -> None:
        if roadmap.status != "Active":
            raise ConflictError(ACTIVE_REQUIRED)

    def _check_overlap(
        self,
        roadmap_id: UUID,
        start: datetime,
        end: datetime,
        *,
        rescheduling_session_id: UUID | None = None,
    ) -> None:
        if self.sessions.has_overlap(roadmap_id, start, end, exclude_id=rescheduling_session_id):
            raise ConflictError(PROPOSED_OVERLAP if rescheduling_session_id else SESSION_OVERLAP)

    def _transition(
        self,
        session: ClassSession,
        actor_id: UUID,
        after: SessionStatus,
        action: str,
        now: datetime,
        conflict_message: str,
        **fields: object,
    ) -> None:
        before = session.status
        if not self.sessions.transition(session.id, before, after, now, **fields):
            raise ConflictError(conflict_message)
        self.audit.record_transition(
            actor_id=actor_id,
            entity="ClassSession",
            entity_id=session.id,
            action=action,
            from_status=before,
            to_status=after,
            created_at=now,
        )

    def _commit_and_notify(
        self, roadmap: LearningRoadmap, actor: CurrentUserResponse, message: str
    ) -> None:
        if actor.role == ROLE_TUTOR:
            recipient_id, path = roadmap.parent_id, "parent"
        else:
            recipient_id, path = roadmap.tutor_id, "tutor"
        pending = self.notifications.queue_many(
            [recipient_id],
            NotificationType.SESSION,
            "Cập nhật buổi học",
            message,
            link=f"/{path}/roadmaps/{roadmap.id}?tab=sessions",
        )
        self.sessions.commit()
        self.notifications.dispatch_emails(pending)
