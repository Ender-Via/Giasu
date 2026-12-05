from uuid import UUID, uuid4

from app.core.clock import as_utc, as_utc_or_none, utc_now
from app.core.constants import NotificationType, TutorProfileStatus
from app.core.recruitment_status import TutorApplicationStatus, TutorRequestStatus
from app.db.models import TutorApplication
from app.repositories.audit_logs import AuditLogRepository
from app.repositories.conversations import ConversationRepository
from app.repositories.learning_roadmaps import RoadmapRepository
from app.repositories.recruitment import RecruitmentRepository
from app.repositories.tutor_applications import TutorApplicationRepository
from app.repositories.tutor_profiles import TutorProfileRepository
from app.repositories.violation_reports import ViolationReportRepository
from app.schemas.tutor_applications import (
    ApplicationDetail,
    ApplicationItem,
    ApplicationListItem,
    ApplicationPage,
    ApplicationQuery,
    ApplicationResult,
    ApplyRequest,
)
from app.services.errors import ConflictError, NotFoundError
from app.services.notifications import NotificationService
from app.services.recruitment import REQUEST_NOT_FOUND
from app.services.sanctions import ensure_feature_not_locked
from app.services.tutor_profile_rules import profile_not_found
from app.services.tutor_request_mapping import summarize_request

MAX_WAITING_APPLICATIONS = 5
APPLICATION_NOT_FOUND = "Không tìm thấy phiếu ứng tuyển."
APPLICATION_CANNOT_WITHDRAW = "Chỉ rút được phiếu đang chờ xử lý hoặc đã xem."


def _application_item(
    application: TutorApplication, conversation_id: UUID | None = None
) -> ApplicationItem:
    return ApplicationItem(
        id=application.id,
        status=application.status,
        requestId=application.request_id,
        profileId=application.profile_id,
        profileTitle=application.profile.title,
        request=summarize_request(application.request),
        requestAvailable=application.request.status == TutorRequestStatus.RECRUITING,
        trialScheduledAtUtc=as_utc_or_none(application.trial_scheduled_at),
        trialNote=application.trial_note,
        decisionReason=application.decision_reason,
        conversationId=conversation_id,
        createdAtUtc=as_utc(application.created_at),
        updatedAtUtc=as_utc(application.updated_at),
    )


def to_application_detail(
    application: TutorApplication, conversation_id: UUID | None = None
) -> ApplicationDetail:
    return ApplicationDetail(
        **_application_item(application, conversation_id).model_dump(),
        introduction=application.introduction,
    )


class TutorApplicationService:
    def __init__(
        self,
        applications: TutorApplicationRepository,
        requests: RecruitmentRepository,
        profiles: TutorProfileRepository,
        audit: AuditLogRepository,
        notifications: NotificationService,
        conversations: ConversationRepository | None = None,
        sanctions: ViolationReportRepository | None = None,
        roadmaps: RoadmapRepository | None = None,
    ) -> None:
        self.applications = applications
        self.requests = requests
        self.profiles = profiles
        self.audit = audit
        self.notifications = notifications
        self.conversations = conversations
        self.sanctions = sanctions
        self.roadmaps = roadmaps

    def apply(self, tutor_id: UUID, body: ApplyRequest) -> ApplicationResult:
        ensure_feature_not_locked(self.sanctions, tutor_id)
        # Cùng thứ tự khóa tin trước như thao tác đóng tin trong FR-05.
        request = self.requests.get_request(body.requestId, for_update=True)
        if request is None or request.status in (
            TutorRequestStatus.PENDING_REVIEW,
            TutorRequestStatus.REJECTED,
        ):
            raise NotFoundError(REQUEST_NOT_FOUND)
        if not self.profiles.lock_tutor(tutor_id):
            raise profile_not_found()
        profile = self.profiles.get_for_tutor(tutor_id, body.profileId, for_update=True)
        if profile is None:
            raise profile_not_found()
        if request.status != TutorRequestStatus.RECRUITING:
            raise ConflictError("Tin không còn nhận ứng tuyển.")
        if profile.status != TutorProfileStatus.APPROVED:
            raise ConflictError("Chỉ ứng tuyển được bằng hồ sơ đã duyệt.")
        if self.requests.count_open_applications(request.id, tutor_id):
            raise ConflictError("Bạn đã ứng tuyển tin này.")
        if self.applications.count_waiting(tutor_id) >= MAX_WAITING_APPLICATIONS:
            raise ConflictError(
                "Bạn đã có 5 phiếu đang chờ xử lý. Rút bớt phiếu hoặc chờ phụ huynh phản hồi."
            )

        now = utc_now()
        application = TutorApplication(
            id=uuid4(),
            request_id=request.id,
            tutor_id=tutor_id,
            profile_id=profile.id,
            introduction=body.introduction,
            status=TutorApplicationStatus.PENDING,
            created_at=now,
            updated_at=now,
        )
        self.applications.add(application)
        self.audit.record_transition(
            actor_id=tutor_id,
            entity="TutorApplication",
            entity_id=application.id,
            action="Apply",
            from_status=None,
            to_status=TutorApplicationStatus.PENDING,
            created_at=now,
        )
        pending_emails = self.notifications.queue_many(
            [request.parent_id],
            NotificationType.NEW_APPLICATION,
            "Có phiếu ứng tuyển mới",
            f"Tin tìm gia sư môn {request.subject.name} vừa nhận được một phiếu ứng tuyển.",
            link="/parent/jobs",
        )
        self.applications.commit()
        self.notifications.dispatch_emails(pending_emails)
        return ApplicationResult(id=application.id, status=TutorApplicationStatus.PENDING)

    def list_mine(self, tutor_id: UUID, query: ApplicationQuery) -> ApplicationPage:
        applications, total = self.applications.list_for_tutor(tutor_id, query)
        conversation_ids = (
            self.conversations.get_ids_by_application_ids([item.id for item in applications])
            if self.conversations is not None
            else {}
        )
        hired_ids = [
            item.id for item in applications if item.status == TutorApplicationStatus.HIRED
        ]
        roadmap_ids = (
            self.roadmaps.get_ids_by_application_ids(hired_ids) if self.roadmaps is not None else {}
        )
        return ApplicationPage(
            items=[
                ApplicationListItem(
                    **_application_item(item, conversation_ids.get(item.id)).model_dump(),
                    roadmapId=roadmap_ids.get(item.id),
                )
                for item in applications
            ],
            page=query.page,
            pageSize=query.pageSize,
            totalCount=total,
            openCount=self.applications.count_waiting(tutor_id),
        )

    def get_mine(self, tutor_id: UUID, application_id: UUID) -> ApplicationDetail:
        application = self.applications.get_for_tutor(tutor_id, application_id)
        if application is None:
            raise NotFoundError(APPLICATION_NOT_FOUND)
        conversation = (
            self.conversations.get_by_application_id(application.id)
            if self.conversations is not None
            else None
        )
        return to_application_detail(
            application, conversation.id if conversation is not None else None
        )

    def withdraw(self, tutor_id: UUID, application_id: UUID) -> ApplicationResult:
        application = self.applications.get_for_tutor(tutor_id, application_id, for_update=True)
        if application is None:
            raise NotFoundError(APPLICATION_NOT_FOUND)
        previous = application.status
        if previous not in TutorApplicationStatus.WAITING:
            raise ConflictError(APPLICATION_CANNOT_WITHDRAW)
        now = utc_now()
        if not self.applications.withdraw(tutor_id, application_id, previous, now):
            raise ConflictError(APPLICATION_CANNOT_WITHDRAW)
        self.audit.record_transition(
            actor_id=tutor_id,
            entity="TutorApplication",
            entity_id=application_id,
            action="Withdraw",
            from_status=previous,
            to_status=TutorApplicationStatus.WITHDRAWN,
            created_at=now,
        )
        self.applications.commit()
        return ApplicationResult(id=application_id, status=TutorApplicationStatus.WITHDRAWN)
