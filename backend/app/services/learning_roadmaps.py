from datetime import datetime
from uuid import UUID, uuid4

from app.core.clock import VIETNAM_TIMEZONE, as_utc, as_utc_or_none, utc_now
from app.core.constants import AUDIT_CANCEL_AFTER_ROADMAP_END, NotificationType
from app.core.recruitment_status import TutorApplicationStatus
from app.db.models import LearningRoadmap, RoadmapPlanItem
from app.repositories.class_sessions import ClassSessionRepository
from app.repositories.learning_roadmaps import RoadmapRepository
from app.repositories.reputation import ReputationRepository
from app.repositories.tutor_applications import TutorApplicationRepository
from app.schemas.learning_roadmaps import (
    CreateRoadmapRequest,
    PlanItem,
    RoadmapContact,
    RoadmapCounterpart,
    RoadmapDetail,
    RoadmapEndResult,
    RoadmapListItem,
    RoadmapPage,
    RoadmapQuery,
    RoadmapRelation,
    RoadmapResult,
    RoadmapStatus,
    RoadmapWriteRequest,
    ScheduleSlot,
)
from app.schemas.reviews import ReputationSummary
from app.services.audit_logs import AuditLogService
from app.services.errors import ConflictError, InvalidInputError, NotFoundError
from app.services.notifications import NotificationService
from app.services.reputation import ReputationService
from app.services.session_scheduling import generate_session_window
from app.services.tutor_applications import APPLICATION_NOT_FOUND
from app.services.tutor_avatars import TutorAvatarUrls

NOT_FOUND = "Không tìm thấy lộ trình."
DRAFT_REQUIRED = "Chỉ sửa được lộ trình ở trạng thái Nháp."
PENDING_REQUIRED = "Lộ trình không ở trạng thái chờ phụ huynh duyệt."
ACTIVE_REQUIRED = "Chỉ đánh dấu được kế hoạch của lộ trình đang học."
ACTIVE_END_REQUIRED = "Chỉ kết thúc được lộ trình đang học."


def _plan_item(item: RoadmapPlanItem) -> PlanItem:
    return PlanItem(
        id=item.id,
        weekNumber=item.week_number,
        plannedContent=item.planned_content,
        plannedSessions=item.planned_sessions,
        isDone=item.is_done,
    )


def _list_item(roadmap: LearningRoadmap, *, is_tutor: bool) -> RoadmapListItem:
    counterpart = roadmap.parent if is_tutor else roadmap.tutor
    return RoadmapListItem(
        id=roadmap.id,
        status=roadmap.status,
        applicationId=roadmap.application_id,
        studentName=None if is_tutor else roadmap.student.full_name,
        studentGradeLevel=roadmap.student.grade_level,
        subjectName=roadmap.subject.name,
        counterpart=RoadmapCounterpart(fullName=counterpart.user.full_name),
        startDate=roadmap.start_date,
        feePerSession=roadmap.fee_per_session,
        updatedAtUtc=as_utc(roadmap.updated_at),
    )


def _detail(
    roadmap: LearningRoadmap, *, is_tutor: bool, reputation: ReputationSummary
) -> RoadmapDetail:
    request = roadmap.application.request
    counterpart = roadmap.parent if is_tutor else roadmap.tutor
    return RoadmapDetail(
        id=roadmap.id,
        status=roadmap.status,
        applicationId=roadmap.application_id,
        goal=roadmap.goal,
        scheduleSlots=[ScheduleSlot.model_validate(slot) for slot in roadmap.schedule_slots],
        scheduleNote=roadmap.schedule_note,
        feePerSession=roadmap.fee_per_session,
        startDate=roadmap.start_date,
        endDate=roadmap.end_date,
        planItems=[_plan_item(item) for item in roadmap.plan_items],
        parentFeedback=roadmap.parent_feedback,
        relation=RoadmapRelation(
            subjectName=roadmap.subject.name,
            educationLevel=request.education_level,
            sessionsPerWeek=request.sessions_per_week,
            teachingMode=request.teaching_mode,
            province=request.province,
            ward=request.ward,
            address=request.address,
            requirements=request.requirements,
            studentName=None if is_tutor else roadmap.student.full_name,
            studentGradeLevel=roadmap.student.grade_level,
            counterpart=RoadmapContact(
                fullName=counterpart.user.full_name,
                phone=counterpart.phone,
                reputation=reputation,
            ),
        ),
        createdAtUtc=as_utc(roadmap.created_at),
        updatedAtUtc=as_utc(roadmap.updated_at),
        submittedAtUtc=as_utc_or_none(roadmap.submitted_at),
        approvedAtUtc=as_utc_or_none(roadmap.approved_at),
        endedAtUtc=as_utc_or_none(roadmap.ended_at),
    )


class RoadmapService:
    def __init__(
        self,
        roadmaps: RoadmapRepository,
        applications: TutorApplicationRepository,
        audit: AuditLogService,
        notifications: NotificationService,
        sessions: ClassSessionRepository,
        reputation: ReputationService | None = None,
        avatars: TutorAvatarUrls | None = None,
    ) -> None:
        self.roadmaps = roadmaps
        self.applications = applications
        self.audit = audit
        self.notifications = notifications
        self.sessions = sessions
        self.reputation = reputation or ReputationService(ReputationRepository(roadmaps.db))
        self.avatars = avatars

    def list_mine(self, user_id: UUID, query: RoadmapQuery, *, is_tutor: bool) -> RoadmapPage:
        rows, total = self.roadmaps.list_mine(user_id, is_tutor=is_tutor, query=query)
        items = [_list_item(roadmap, is_tutor=is_tutor) for roadmap in rows]
        if not is_tutor:
            self._attach_avatars(
                [
                    (item.counterpart, roadmap.tutor.avatar_file_ref)
                    for item, roadmap in zip(items, rows, strict=True)
                ]
            )
        return RoadmapPage(
            items=items,
            page=query.page,
            pageSize=query.pageSize,
            totalCount=total,
        )

    def get_detail(self, user_id: UUID, roadmap_id: UUID, *, is_tutor: bool) -> RoadmapDetail:
        roadmap = self.roadmaps.get_for_participant(roadmap_id, user_id, is_tutor=is_tutor)
        if roadmap is None:
            raise NotFoundError(NOT_FOUND)
        counterpart_id = roadmap.parent_id if is_tutor else roadmap.tutor_id
        reputation = self.reputation.get_summary(counterpart_id)
        detail = _detail(roadmap, is_tutor=is_tutor, reputation=reputation)
        if not is_tutor:
            self._attach_avatars([(detail.relation.counterpart, roadmap.tutor.avatar_file_ref)])
        return detail

    def _attach_avatars(self, targets: list[tuple[RoadmapCounterpart, str | None]]) -> None:
        if self.avatars is not None:
            self.roadmaps.rollback()
            self.avatars.attach(targets)

    def create(self, tutor_id: UUID, body: CreateRoadmapRequest) -> RoadmapResult:
        # Khóa phiếu để hai lần tạo đồng thời chỉ có một lần thành công.
        application = self.applications.get_for_tutor(tutor_id, body.applicationId, for_update=True)
        if application is None:
            raise NotFoundError(APPLICATION_NOT_FOUND)
        if application.status != TutorApplicationStatus.HIRED:
            raise ConflictError("Chỉ tạo lộ trình cho phiếu đã nhận dạy chính thức.")
        if self.roadmaps.get_ids_by_application_ids([application.id]):
            raise ConflictError("Phiếu này đã có lộ trình.")

        request = application.request
        now = utc_now()
        roadmap = LearningRoadmap(
            id=uuid4(),
            application_id=application.id,
            tutor_id=application.tutor_id,
            parent_id=request.parent_id,
            student_id=request.student_id,
            subject_id=request.subject_id,
            status="Draft",
            created_at=now,
        )
        self._write_content(roadmap, body, now)
        self.roadmaps.add(roadmap)
        self.roadmaps.replace_plan(roadmap.id, body.planItems)
        self.audit.record_transition(
            actor_id=tutor_id,
            entity="LearningRoadmap",
            entity_id=roadmap.id,
            action="Create",
            from_status=None,
            to_status="Draft",
            created_at=now,
        )
        self.roadmaps.commit()
        return RoadmapResult(id=roadmap.id, status="Draft")

    def update(self, tutor_id: UUID, roadmap_id: UUID, body: RoadmapWriteRequest) -> RoadmapResult:
        roadmap = self._lock(tutor_id, roadmap_id, is_tutor=True)
        if roadmap.status != "Draft":
            raise ConflictError(DRAFT_REQUIRED)
        self._write_content(roadmap, body, utc_now())
        self.roadmaps.replace_plan(roadmap.id, body.planItems)
        self.roadmaps.commit()
        return RoadmapResult(id=roadmap.id, status="Draft")

    def submit(self, tutor_id: UUID, roadmap_id: UUID) -> RoadmapResult:
        roadmap = self._lock(tutor_id, roadmap_id, is_tutor=True)
        if roadmap.status != "Draft":
            raise ConflictError(DRAFT_REQUIRED)
        now = utc_now()
        if roadmap.start_date < now.astimezone(VIETNAM_TIMEZONE).date():
            raise InvalidInputError(
                errors=["Ngày bắt đầu (startDate) phải từ hôm nay trở đi theo giờ Việt Nam."]
            )
        return self._change_status(
            roadmap,
            "PendingParent",
            "Submit",
            actor_id=tutor_id,
            now=now,
            message="Gia sư đã gửi lộ trình học để bạn duyệt.",
            conflict_message=DRAFT_REQUIRED,
            submitted_at=now,
        )

    def approve(self, parent_id: UUID, roadmap_id: UUID) -> RoadmapResult:
        roadmap = self._lock(parent_id, roadmap_id, is_tutor=False)
        if roadmap.status != "PendingParent":
            raise ConflictError(PENDING_REQUIRED)
        now = utc_now()
        generate_session_window(roadmap, self.sessions, self.audit, parent_id, now)
        return self._change_status(
            roadmap,
            "Active",
            "Approve",
            actor_id=parent_id,
            now=now,
            message="Phụ huynh đã đồng ý với lộ trình học.",
            conflict_message=PENDING_REQUIRED,
            parent_feedback=None,
            approved_at=now,
        )

    def request_changes(self, parent_id: UUID, roadmap_id: UUID, feedback: str) -> RoadmapResult:
        roadmap = self._lock(parent_id, roadmap_id, is_tutor=False)
        if roadmap.status != "PendingParent":
            raise ConflictError(PENDING_REQUIRED)
        return self._change_status(
            roadmap,
            "Draft",
            "RequestChanges",
            actor_id=parent_id,
            now=utc_now(),
            message="Phụ huynh đã yêu cầu chỉnh sửa lộ trình học.",
            conflict_message=PENDING_REQUIRED,
            parent_feedback=feedback,
        )

    def end(self, actor_id: UUID, roadmap_id: UUID, *, is_tutor: bool) -> RoadmapEndResult:
        roadmap = self._lock(actor_id, roadmap_id, is_tutor=is_tutor)
        if roadmap.status != "Active":
            raise ConflictError(ACTIVE_END_REQUIRED)
        now = utc_now()
        cancelled_session_ids = self.sessions.cancel_scheduled_sessions(roadmap.id, now)
        for session_id in cancelled_session_ids:
            self.audit.record_transition(
                actor_id=actor_id,
                entity="ClassSession",
                entity_id=session_id,
                action=AUDIT_CANCEL_AFTER_ROADMAP_END,
                from_status="Scheduled",
                to_status="Cancelled",
                created_at=now,
            )
        actor_label = "Gia sư" if is_tutor else "Phụ huynh"
        result = self._change_status(
            roadmap,
            "Ended",
            "End",
            actor_id=actor_id,
            now=now,
            message=f"{actor_label} đã kết thúc lộ trình học.",
            conflict_message=ACTIVE_END_REQUIRED,
            ended_at=now,
        )
        return RoadmapEndResult(id=result.id, status=result.status, endedAtUtc=now)

    def set_completion(
        self, tutor_id: UUID, roadmap_id: UUID, item_id: UUID, is_done: bool
    ) -> PlanItem:
        roadmap = self._lock(tutor_id, roadmap_id, is_tutor=True)
        item = self.roadmaps.get_plan_item(roadmap.id, item_id)
        if item is None:
            raise NotFoundError("Không tìm thấy mục kế hoạch.")
        if roadmap.status != "Active":
            raise ConflictError(ACTIVE_REQUIRED)
        if item.is_done != is_done:
            item.is_done = is_done
            roadmap.updated_at = utc_now()
            self.roadmaps.commit()
        return _plan_item(item)

    def _lock(self, user_id: UUID, roadmap_id: UUID, *, is_tutor: bool) -> LearningRoadmap:
        roadmap = self.roadmaps.get_for_participant(
            roadmap_id, user_id, is_tutor=is_tutor, for_update=True
        )
        if roadmap is None:
            raise NotFoundError(NOT_FOUND)
        return roadmap

    @staticmethod
    def _write_content(roadmap: LearningRoadmap, body: RoadmapWriteRequest, now: datetime) -> None:
        roadmap.goal = body.goal
        roadmap.schedule_slots = [slot.model_dump() for slot in body.scheduleSlots]
        roadmap.schedule_note = body.scheduleNote
        roadmap.fee_per_session = body.feePerSession
        roadmap.start_date = body.startDate
        roadmap.end_date = body.endDate
        roadmap.updated_at = now

    def _change_status(
        self,
        roadmap: LearningRoadmap,
        status: RoadmapStatus,
        action: str,
        *,
        actor_id: UUID,
        now: datetime,
        message: str,
        conflict_message: str,
        **fields: object,
    ) -> RoadmapResult:
        before = roadmap.status
        if not self.roadmaps.transition(roadmap.id, before, status, now, **fields):
            raise ConflictError(conflict_message)
        self.audit.record_transition(
            actor_id=actor_id,
            entity="LearningRoadmap",
            entity_id=roadmap.id,
            action=action,
            from_status=before,
            to_status=status,
            created_at=now,
        )
        if actor_id == roadmap.tutor_id:
            recipient_id = roadmap.parent_id
            recipient_path = "parent"
        else:
            recipient_id = roadmap.tutor_id
            recipient_path = "tutor"
        pending = self.notifications.queue_many(
            [recipient_id],
            NotificationType.ROADMAP,
            "Cập nhật lộ trình học",
            message,
            link=f"/{recipient_path}/roadmaps/{roadmap.id}",
        )
        self.roadmaps.commit()
        self.notifications.dispatch_emails(pending)
        return RoadmapResult(id=roadmap.id, status=status)
