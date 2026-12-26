from datetime import datetime, timedelta
from uuid import UUID

from app.core.clock import as_utc, as_utc_or_none, utc_now
from app.core.constants import NotificationType, VerificationStatus
from app.core.recruitment_status import TutorApplicationStatus as ApplicationStatus
from app.core.recruitment_status import TutorRequestStatus
from app.db.models import TutorApplication, TutorRequest
from app.repositories.conversations import ConversationRepository
from app.repositories.parent_candidates import ParentCandidateRepository
from app.repositories.recruitment import RecruitmentRepository
from app.repositories.reputation import ReputationRepository
from app.schemas.parent_candidates import (
    CandidateDetail,
    CandidateItem,
    CandidatePage,
    CandidateProfile,
    CandidateProfileDetail,
    CandidateReview,
    CandidateTutor,
    CandidateTutorContact,
    TrialInvitation,
)
from app.schemas.tutor_applications import ApplicationQuery, ApplicationResult
from app.services.audit_logs import AuditLogService
from app.services.errors import ConflictError, InvalidInputError, NotFoundError
from app.services.notifications import NotificationService, PendingEmail
from app.services.recruitment import REQUEST_NOT_FOUND
from app.services.reputation import ReputationService
from app.services.tutor_applications import APPLICATION_NOT_FOUND, to_application_detail
from app.services.tutor_avatars import TutorAvatarUrls

RECENT_REVIEW_LIMIT = 5
REQUEST_UNAVAILABLE = "Tin không còn nhận ứng tuyển."
CANNOT_REJECT = "Chỉ từ chối được phiếu đang chờ xử lý hoặc đã xem."
CANNOT_INVITE = "Chỉ mời dạy thử phiếu đang chờ xử lý hoặc đã xem."
CANNOT_DECIDE = "Chỉ quyết định được phiếu đã mời dạy thử."


def _profile_summary(application: TutorApplication, evidence_count: int) -> CandidateProfile:
    profile = application.profile
    return CandidateProfile(
        id=profile.id,
        title=profile.title,
        subjectNames=[subject.name for subject in profile.subjects],
        educationLevel=profile.education_level,
        teachingMode=profile.teaching_mode,
        province=profile.province,
        teachingWards=profile.teaching_wards,
        expectedFeePerSession=profile.expected_fee_per_session,
        evidenceCount=evidence_count,
    )


def _tutor_summary(application: TutorApplication) -> CandidateTutor:
    tutor = application.tutor
    return CandidateTutor(
        fullName=tutor.user.full_name, verificationStatus=tutor.verification_status
    )


class ParentCandidateService:
    def __init__(
        self,
        candidates: ParentCandidateRepository,
        requests: RecruitmentRepository,
        audit: AuditLogService,
        notifications: NotificationService,
        conversations: ConversationRepository | None = None,
        reputation: ReputationService | None = None,
        avatars: TutorAvatarUrls | None = None,
    ) -> None:
        self.candidates = candidates
        self.requests = requests
        self.audit = audit
        self.notifications = notifications
        self.conversations = conversations
        self.reputation = reputation or ReputationService(ReputationRepository(candidates.db))
        self.avatars = avatars

    def list_candidates(
        self, parent_id: UUID, request_id: UUID, query: ApplicationQuery
    ) -> CandidatePage:
        if not self.candidates.owns_request(parent_id, request_id):
            raise NotFoundError(REQUEST_NOT_FOUND)
        rows, total = self.candidates.list_for_request_with_conversations(request_id, query)
        items = [
            CandidateItem(
                id=application.id,
                status=application.status,
                createdAtUtc=as_utc(application.created_at),
                updatedAtUtc=as_utc(application.updated_at),
                tutor=_tutor_summary(application),
                profile=_profile_summary(application, count),
                trialScheduledAtUtc=as_utc_or_none(application.trial_scheduled_at),
                conversationId=conversation_id,
            )
            for application, count, conversation_id in rows
        ]
        avatars = [
            (item.tutor, row[0].tutor.avatar_file_ref)
            for item, row in zip(items, rows, strict=True)
        ]
        if self.avatars is not None:
            self.requests.rollback()
            self.avatars.attach(avatars)
        return CandidatePage(
            items=items,
            totalCount=total,
            page=query.page,
            pageSize=query.pageSize,
        )

    def get_detail(self, parent_id: UUID, application_id: UUID) -> CandidateDetail:
        request, application = self._lock(parent_id, application_id)
        if application.status == ApplicationStatus.PENDING:
            self._transition(parent_id, application, ApplicationStatus.VIEWED, "View", utc_now())
        application, evidence_count = self.candidates.get_detail(request.id, application_id)
        tutor: CandidateTutor | CandidateTutorContact = _tutor_summary(application)
        if application.status == ApplicationStatus.HIRED:
            tutor = CandidateTutorContact(**tutor.model_dump(), phone=application.tutor.phone)
        conversation = (
            self.conversations.get_by_application_id(application.id)
            if self.conversations is not None
            else None
        )
        reputation = self.reputation.get_summary(application.tutor_id)
        response = CandidateDetail(
            **to_application_detail(
                application, conversation.id if conversation is not None else None
            ).model_dump(),
            tutor=tutor,
            profile=CandidateProfileDetail(
                **_profile_summary(application, evidence_count).model_dump(),
                description=application.profile.description,
            ),
            reputation=reputation,
            university=(
                self.candidates.get_verified_university(application.tutor_id)
                if application.tutor.verification_status == VerificationStatus.VERIFIED
                else None
            ),
            completedSessions=self.candidates.count_completed_sessions(application.tutor_id),
            recentReviews=[
                CandidateReview(
                    id=review.id,
                    stars=review.stars,
                    comment=review.comment,
                    createdAtUtc=as_utc(review.created_at),
                )
                for review in self.candidates.list_recent_reviews(
                    application.tutor_id, RECENT_REVIEW_LIMIT
                )
            ],
        )
        avatar_ref = application.tutor.avatar_file_ref
        # Luôn kết thúc transaction để nhả khóa tin và phiếu trước khi gọi Storage.
        self.requests.commit()
        if self.avatars is not None:
            self.avatars.attach([(response.tutor, avatar_ref)])
        return response

    def reject(
        self, parent_id: UUID, application_id: UUID, reason: str | None
    ) -> ApplicationResult:
        _, application = self._lock(parent_id, application_id)
        if application.status not in ApplicationStatus.WAITING:
            raise ConflictError(CANNOT_REJECT)
        self._transition(
            parent_id,
            application,
            ApplicationStatus.REJECTED,
            "Reject",
            utc_now(),
            decision_reason=reason,
        )
        return self._notify_and_commit(
            application, ApplicationStatus.REJECTED, "Phụ huynh đã từ chối phiếu ứng tuyển của bạn."
        )

    def invite(
        self, parent_id: UUID, application_id: UUID, body: TrialInvitation
    ) -> ApplicationResult:
        request, application = self._lock(parent_id, application_id)
        self._require_recruiting(request)
        if application.status not in ApplicationStatus.WAITING:
            raise ConflictError(CANNOT_INVITE)
        now = utc_now()
        scheduled_at = as_utc(body.trialScheduledAtUtc)
        if not now < scheduled_at <= now + timedelta(days=30):
            raise InvalidInputError(errors=["Thời gian dạy thử phải trong 30 ngày tới."])
        self._transition(
            parent_id,
            application,
            ApplicationStatus.TRIAL_INVITED,
            "InviteTrial",
            now,
            trial_scheduled_at=scheduled_at,
            trial_note=body.trialNote,
        )
        return self._notify_and_commit(
            application, ApplicationStatus.TRIAL_INVITED, "Phụ huynh đã mời bạn dạy thử."
        )

    def not_hire(
        self, parent_id: UUID, application_id: UUID, reason: str | None
    ) -> ApplicationResult:
        _, application = self._lock(parent_id, application_id)
        if application.status != ApplicationStatus.TRIAL_INVITED:
            raise ConflictError(CANNOT_DECIDE)
        self._transition(
            parent_id,
            application,
            ApplicationStatus.NOT_HIRED,
            "NotHire",
            utc_now(),
            decision_reason=reason,
        )
        return self._notify_and_commit(
            application, ApplicationStatus.NOT_HIRED, "Phụ huynh chưa chọn bạn dạy chính thức."
        )

    def hire(self, parent_id: UUID, application_id: UUID) -> ApplicationResult:
        request, winner = self._lock(parent_id, application_id)
        self._require_recruiting(request)
        if winner.status != ApplicationStatus.TRIAL_INVITED:
            raise ConflictError(CANNOT_DECIDE)

        open_applications = self.requests.lock_open_applications(request.id)
        now = utc_now()
        request.status = TutorRequestStatus.HIRED
        request.updated_at = now
        self.audit.record_transition(
            actor_id=parent_id,
            entity="TutorRequest",
            entity_id=request.id,
            action="Hire",
            from_status=TutorRequestStatus.RECRUITING,
            to_status=TutorRequestStatus.HIRED,
            created_at=now,
        )

        self._transition(parent_id, winner, ApplicationStatus.HIRED, "Hire", now)
        other_tutor_ids = []
        for application in open_applications:
            if application.id == winner.id:
                continue
            self._transition(
                parent_id,
                application,
                ApplicationStatus.CLOSE_TRANSITIONS[application.status],
                "HireOther",
                now,
            )
            other_tutor_ids.append(application.tutor_id)

        pending = self._queue([winner.tutor_id], "Phụ huynh đã chọn bạn dạy chính thức.")
        pending += self._queue(other_tutor_ids, "Tin đã tuyển được gia sư khác.")
        self.requests.commit()
        self.notifications.dispatch_emails(pending)
        return ApplicationResult(id=winner.id, status=ApplicationStatus.HIRED)

    def _lock(self, parent_id: UUID, application_id: UUID) -> tuple[TutorRequest, TutorApplication]:
        request_id = self.candidates.find_owned_request_id(parent_id, application_id)
        if request_id is None:
            raise NotFoundError(APPLICATION_NOT_FOUND)
        # Khóa tin trước phiếu, cùng thứ tự với ứng tuyển và đóng tin.
        request = self.requests.get_request(request_id, parent_id=parent_id, for_update=True)
        if request is None:
            raise NotFoundError(APPLICATION_NOT_FOUND)
        application = self.candidates.lock_application(request_id, application_id)
        if application is None:
            raise NotFoundError(APPLICATION_NOT_FOUND)
        return request, application

    @staticmethod
    def _require_recruiting(request: TutorRequest) -> None:
        if request.status != TutorRequestStatus.RECRUITING:
            raise ConflictError(REQUEST_UNAVAILABLE)

    def _transition(
        self,
        parent_id: UUID,
        application: TutorApplication,
        after: str,
        action: str,
        now: datetime,
        **fields: object,
    ) -> None:
        before = application.status
        if not self.candidates.transition(application.id, before, after, now, **fields):
            raise ConflictError("Phiếu ứng tuyển vừa thay đổi. Vui lòng tải lại.")
        self.audit.record_transition(
            actor_id=parent_id,
            entity="TutorApplication",
            entity_id=application.id,
            action=action,
            from_status=before,
            to_status=after,
            created_at=now,
        )

    def _queue(self, tutor_ids: list[UUID], message: str) -> list[PendingEmail]:
        return self.notifications.queue_many(
            tutor_ids,
            NotificationType.APPLICATION_STATUS,
            "Cập nhật phiếu ứng tuyển",
            message,
            link="/tutor/applications",
        )

    def _notify_and_commit(
        self, application: TutorApplication, status: str, message: str
    ) -> ApplicationResult:
        pending = self._queue([application.tutor_id], message)
        self.requests.commit()
        self.notifications.dispatch_emails(pending)
        return ApplicationResult(id=application.id, status=status)
