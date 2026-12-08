import logging
from datetime import datetime, timedelta
from typing import cast
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError

from app.core.clock import as_utc, as_utc_or_none, utc_now
from app.core.constants import (
    ROLE_ID_TUTOR,
    ROLE_PARENT,
    ROLE_TUTOR,
    NotificationType,
    SanctionType,
    ViolationCategory,
    ViolationReportStatus,
)
from app.core.file_storage import SIGNED_URL_TTL_SECONDS, FileStorage, FileStorageError
from app.core.file_validation import (
    STORAGE_EXTENSIONS,
    IncomingFile,
    ValidatedFile,
    validate_evidence_file,
)
from app.db.models import AccountSanction, User, ViolationEvidence, ViolationReport
from app.repositories.reputation import ReputationRepository
from app.repositories.reputation_flags import ReputationFlagRepository
from app.repositories.violation_reports import ViolationReportRepository
from app.schemas.violation_reports import (
    MAX_VIOLATION_EVIDENCES,
    MSG_INVALID_CATEGORY,
    MSG_INVALID_DESCRIPTION,
    MSG_INVALID_STATUS,
    MSG_INVALID_SUPPLEMENT_NOTE,
    MSG_TOO_MANY_FILES,
    AccountSanctionResponse,
    AccountSanctionSummaryResponse,
    AdminViolationActionResponse,
    AdminViolationReportDetailResponse,
    AdminViolationReportListItemResponse,
    AdminViolationReportPageResponse,
    DismissViolationBody,
    RequestEvidenceBody,
    ResolveViolationBody,
    SanctionTypeName,
    StoredSanctionTypeName,
    ViolationApplicationSummaryResponse,
    ViolationCategoryName,
    ViolationEvidenceResponse,
    ViolationHistoryReportResponse,
    ViolationPartyResponse,
    ViolationPartyRoleName,
    ViolationReportCreatedResponse,
    ViolationReportDetailResponse,
    ViolationReportedUserHistoryResponse,
    ViolationReportedUserResponse,
    ViolationReportListItemResponse,
    ViolationReportMessageItemResponse,
    ViolationReportMessageListResponse,
    ViolationReportMessagesQuery,
    ViolationReportPageResponse,
    ViolationReportStatusName,
    trim_text,
    validate_category,
    validate_description,
    validate_supplement_note,
)
from app.services.audit_logs import AuditLogService
from app.services.errors import ConflictError, InvalidInputError, NotFoundError
from app.services.notifications import NotificationPayload, NotificationService
from app.services.reputation import ReputationService
from app.services.reputation_flags import ReputationFlagService

logger = logging.getLogger(__name__)

MSG_APPLICATION_NOT_FOUND = "Không tìm thấy phiếu ứng tuyển."
MSG_REPORT_NOT_FOUND = "Không tìm thấy báo cáo vi phạm."
MSG_DUPLICATE_ACTIVE_REPORT = "Bạn đã có báo cáo đang xử lý cho phiếu này."
MSG_NOT_NEED_MORE_EVIDENCE = "Báo cáo không ở trạng thái cần bổ sung."
MSG_NOT_SUBMITTED = "Chỉ xử lý được báo cáo ở trạng thái Đã gửi."
MSG_WRONG_SANCTION_TIER = "Chế tài không đúng bậc theo số vi phạm."
SANCTION_LOOKBACK_DAYS = 180

_CATEGORY_LABELS = {
    "Fraud": "Lừa đảo, đòi phí",
    "NoShow": "Không đến buổi học",
    "Harassment": "Quấy rối",
    "Payment": "Tranh chấp tiền",
    "Other": "Khác",
}

_PARTY_ROLE_BY_ID: dict[int, ViolationPartyRoleName] = {
    2: ROLE_TUTOR,
    3: ROLE_PARENT,
}


def _capacity_error(remaining: int) -> ConflictError:
    return ConflictError(
        f"Mỗi báo cáo tối đa {MAX_VIOLATION_EVIDENCES} tệp minh chứng; "
        f"báo cáo này chỉ thêm được {max(remaining, 0)} tệp nữa."
    )


def _validate_files(
    files: list[IncomingFile], *, extra_errors: list[str] | None = None
) -> list[ValidatedFile]:
    errors = list(extra_errors or [])
    if len(files) > MAX_VIOLATION_EVIDENCES:
        errors.append(MSG_TOO_MANY_FILES)

    validated_files: list[ValidatedFile] = []
    for incoming in files:
        validated, file_error = validate_evidence_file(incoming)
        if validated is not None:
            validated_files.append(validated)
        elif file_error is not None:
            errors.append(file_error)

    if errors:
        raise InvalidInputError(errors=errors)
    return validated_files


def _to_list_item(report: ViolationReport) -> ViolationReportListItemResponse:
    return ViolationReportListItemResponse(
        id=report.id,
        category=cast(ViolationCategoryName, report.category),
        status=cast(ViolationReportStatusName, report.status),
        reportedUserName=report.reported_user.full_name,
        evidenceRequest=report.evidence_request,
        createdAtUtc=as_utc(report.created_at),
        updatedAtUtc=as_utc(report.updated_at),
    )


def _to_admin_list_item(report: ViolationReport) -> AdminViolationReportListItemResponse:
    return AdminViolationReportListItemResponse(
        id=report.id,
        category=cast(ViolationCategoryName, report.category),
        status=cast(ViolationReportStatusName, report.status),
        reporterName=report.reporter.full_name,
        reportedUserName=report.reported_user.full_name,
        createdAtUtc=as_utc(report.created_at),
        updatedAtUtc=as_utc(report.updated_at),
        resolvedAtUtc=as_utc_or_none(report.resolved_at),
    )


def _to_party_response(user: User) -> ViolationPartyResponse:
    role_name = _PARTY_ROLE_BY_ID.get(user.role_id, ROLE_TUTOR)
    phone = None
    if user.tutor is not None:
        phone = user.tutor.phone
    elif user.parent is not None:
        phone = user.parent.phone
    return ViolationPartyResponse(
        id=user.id,
        fullName=user.full_name,
        role=role_name,
        email=user.login_identifier,
        phone=phone,
    )


def _expected_sanction_for_count(count: int) -> SanctionTypeName:
    if count <= 1:
        return SanctionType.NONE
    if count == 2:
        return SanctionType.WARNING
    return SanctionType.FEATURE_LOCK


def _reports_link(role_id: int) -> str:
    return "/tutor/reports" if role_id == 2 else "/parent/reports"


def _notifications_link(role_id: int) -> str:
    return "/tutor/notifications" if role_id == 2 else "/parent/notifications"


def _sanction_notification_message(sanction_type: str, locked_until: datetime | None) -> str:
    if sanction_type == SanctionType.WARNING:
        return "Tài khoản của bạn nhận cảnh cáo do vi phạm quy định."
    if sanction_type == SanctionType.FEATURE_LOCK and locked_until is not None:
        locked_date = as_utc(locked_until).strftime("%d/%m/%Y")
        return f"Tài khoản của bạn bị khóa tính năng đến {locked_date}."
    if sanction_type == SanctionType.PERMANENT_BAN:
        return "Tài khoản của bạn đã bị khóa vĩnh viễn do vi phạm nghiêm trọng."
    return "Báo cáo vi phạm đối với tài khoản của bạn đã được kết luận ghi nhận vi phạm."


def _to_action_response(
    report: ViolationReport, sanction: AccountSanction | None = None
) -> AdminViolationActionResponse:
    return AdminViolationActionResponse(
        id=report.id,
        status=cast(ViolationReportStatusName, report.status),
        evidenceRequest=report.evidence_request,
        resolution=report.resolution,
        sanction=(
            AccountSanctionSummaryResponse(
                id=sanction.id,
                type=cast(StoredSanctionTypeName, sanction.type),
                lockedUntilUtc=as_utc_or_none(sanction.locked_until),
            )
            if sanction is not None
            else None
        ),
        updatedAtUtc=as_utc(report.updated_at),
        resolvedAtUtc=as_utc_or_none(report.resolved_at),
    )


class ViolationReportService:
    def __init__(
        self,
        reports: ViolationReportRepository,
        storage: FileStorage,
        notifications: NotificationService,
        audit: AuditLogService,
        reputation: ReputationService | None = None,
        flags: ReputationFlagService | None = None,
    ) -> None:
        self.reports = reports
        self.storage = storage
        self.notifications = notifications
        self.audit = audit
        self.reputation = reputation or ReputationService(ReputationRepository(reports.db))
        self.flags = flags or ReputationFlagService(
            ReputationFlagRepository(reports.db), audit, notifications
        )

    def create(
        self,
        reporter_id: UUID,
        application_id: UUID,
        category: str | None,
        description: str | None,
        files: list[IncomingFile],
    ) -> ViolationReportCreatedResponse:
        errors: list[str] = []
        clean_category = validate_category(category)
        if clean_category is None:
            errors.append(MSG_INVALID_CATEGORY)

        clean_description = validate_description(description)
        if clean_description is None:
            errors.append(MSG_INVALID_DESCRIPTION)

        validated_files = _validate_files(files, extra_errors=errors)
        assert clean_category is not None and clean_description is not None

        reported_user_id = self._resolve_reported_user_id(reporter_id, application_id)
        if self.reports.has_active_report(reporter_id, application_id):
            raise ConflictError(MSG_DUPLICATE_ACTIVE_REPORT)
        # Nhả phiên đọc trước khi tải tệp lên Storage để không giữ transaction trong lúc gọi mạng.
        self.reports.rollback()

        report_id = uuid4()
        uploaded = self._upload_all(report_id, validated_files)
        try:
            # Kiểm tra lại sau khi upload xong phòng trường hợp phiếu/trạng thái vừa thay đổi.
            reported_user_id = self._resolve_reported_user_id(reporter_id, application_id)
            if self.reports.has_active_report(reporter_id, application_id):
                raise ConflictError(MSG_DUPLICATE_ACTIVE_REPORT)

            now = utc_now()
            report = ViolationReport(
                id=report_id,
                reporter_id=reporter_id,
                reported_user_id=reported_user_id,
                application_id=application_id,
                category=clean_category,
                description=clean_description,
                status=ViolationReportStatus.SUBMITTED,
                created_at=now,
                updated_at=now,
            )
            self.reports.add(report)
            for evidence_id, path, item in uploaded:
                self.reports.add(
                    ViolationEvidence(
                        id=evidence_id,
                        report_id=report.id,
                        file_ref=path,
                        file_name=item.file_name,
                        created_at=now,
                    )
                )

            try:
                self.reports.flush()
            except IntegrityError as exc:
                raise ConflictError(MSG_DUPLICATE_ACTIVE_REPORT) from exc

            self.audit.record_transition(
                actor_id=reporter_id,
                entity="ViolationReport",
                entity_id=report.id,
                action="Submit",
                from_status=None,
                to_status=ViolationReportStatus.SUBMITTED,
                created_at=now,
            )
            category_label = _CATEGORY_LABELS.get(clean_category, clean_category)
            pending_emails = self.notifications.queue_for_active_admins(
                NotificationType.VIOLATION,
                "Có báo cáo vi phạm mới",
                f"Một báo cáo vi phạm ({category_label}) mới vừa được gửi.",
                link="/admin/violations",
            )
            if clean_category == ViolationCategory.FRAUD:
                reported_user = self.reports.get_user(reported_user_id)
                if reported_user is not None and reported_user.role_id == ROLE_ID_TUTOR:
                    pending_emails.extend(
                        self.flags.create_fraud_flag_for_report(
                            reported_user_id, report_id=report.id, now=now
                        )
                    )
            self.reports.commit()
        except Exception:
            self.reports.rollback()
            self._delete_quietly([path for _, path, _ in uploaded])
            raise

        self.notifications.dispatch_emails(pending_emails)
        return ViolationReportCreatedResponse(
            id=report.id,
            status=cast(ViolationReportStatusName, report.status),
        )

    def list_mine(
        self, reporter_id: UUID, *, page: int, page_size: int
    ) -> ViolationReportPageResponse:
        items, total_count = self.reports.list_mine(
            reporter_id, page=page, page_size=page_size
        )
        return ViolationReportPageResponse(
            items=[_to_list_item(item) for item in items],
            page=page,
            pageSize=page_size,
            totalCount=total_count,
        )

    def get_detail(self, reporter_id: UUID, report_id: UUID) -> ViolationReportDetailResponse:
        report = self.reports.get_for_reporter(report_id, reporter_id)
        if report is None:
            raise NotFoundError(MSG_REPORT_NOT_FOUND)

        reported_user_name = report.reported_user.full_name
        evidence_rows = [
            (item.id, item.file_name, item.file_ref, as_utc(item.created_at))
            for item in report.evidences
        ]
        resolution = (
            report.resolution
            if report.status
            in (ViolationReportStatus.RESOLVED, ViolationReportStatus.DISMISSED)
            else None
        )
        response_base = {
            "id": report.id,
            "applicationId": report.application_id,
            "category": cast(ViolationCategoryName, report.category),
            "description": report.description,
            "status": cast(ViolationReportStatusName, report.status),
            "reportedUserName": reported_user_name,
            "evidenceRequest": report.evidence_request,
            "supplementNote": report.supplement_note,
            "resolution": resolution,
            "createdAtUtc": as_utc(report.created_at),
            "updatedAtUtc": as_utc(report.updated_at),
            "resolvedAtUtc": as_utc_or_none(report.resolved_at),
        }
        # Nhả read transaction trước khi gọi Supabase Storage để ký URL.
        self.reports.rollback()

        signed_urls = self._sign_urls([file_ref for _, _, file_ref, _ in evidence_rows])
        return ViolationReportDetailResponse(
            **response_base,
            evidences=[
                ViolationEvidenceResponse(
                    id=evidence_id,
                    fileName=file_name,
                    url=signed_urls.get(file_ref),
                    createdAtUtc=created_at_utc,
                )
                for evidence_id, file_name, file_ref, created_at_utc in evidence_rows
            ],
        )

    def supplement(
        self,
        reporter_id: UUID,
        report_id: UUID,
        note: str | None,
        files: list[IncomingFile],
    ) -> ViolationReportCreatedResponse:
        clean_note = validate_supplement_note(note)
        extra_errors = [MSG_INVALID_SUPPLEMENT_NOTE] if clean_note is None else None
        validated_files = _validate_files(files, extra_errors=extra_errors)
        assert clean_note is not None

        report = self.reports.get_for_reporter(report_id, reporter_id)
        if report is None:
            raise NotFoundError(MSG_REPORT_NOT_FOUND)
        self._ensure_can_supplement(report, len(report.evidences), len(validated_files))
        self.reports.rollback()

        uploaded = self._upload_all(report_id, validated_files)
        try:
            locked = self.reports.get_for_reporter(report_id, reporter_id, for_update=True)
            if locked is None:
                raise NotFoundError(MSG_REPORT_NOT_FOUND)
            existing_count = self.reports.count_evidences(locked.id)
            self._ensure_can_supplement(locked, existing_count, len(uploaded))

            now = utc_now()
            previous_status = locked.status
            locked.status = ViolationReportStatus.SUBMITTED
            locked.supplement_note = clean_note
            locked.updated_at = now
            for evidence_id, path, item in uploaded:
                self.reports.add(
                    ViolationEvidence(
                        id=evidence_id,
                        report_id=locked.id,
                        file_ref=path,
                        file_name=item.file_name,
                        created_at=now,
                    )
                )

            self.audit.record_transition(
                actor_id=reporter_id,
                entity="ViolationReport",
                entity_id=locked.id,
                action="Supplement",
                from_status=previous_status,
                to_status=ViolationReportStatus.SUBMITTED,
                created_at=now,
            )
            pending_emails = self.notifications.queue_for_active_admins(
                NotificationType.VIOLATION,
                "Báo cáo vi phạm đã được bổ sung minh chứng",
                "Người báo cáo vừa bổ sung ghi chú và minh chứng cho báo cáo vi phạm.",
                link="/admin/violations",
            )
            self.reports.commit()
        except Exception:
            self.reports.rollback()
            self._delete_quietly([path for _, path, _ in uploaded])
            raise

        self.notifications.dispatch_emails(pending_emails)
        return ViolationReportCreatedResponse(
            id=locked.id,
            status=cast(ViolationReportStatusName, locked.status),
        )

    def list_for_admin(
        self,
        *,
        status: str | None,
        category: str | None,
        page: int,
        page_size: int,
    ) -> AdminViolationReportPageResponse:
        clean_status = trim_text(status) or ViolationReportStatus.SUBMITTED
        errors: list[str] = []
        if clean_status not in ViolationReportStatus.ALL:
            errors.append(MSG_INVALID_STATUS)

        clean_category = trim_text(category) or None
        if clean_category is not None and clean_category not in ViolationCategory.ALL:
            errors.append(MSG_INVALID_CATEGORY)

        if errors:
            raise InvalidInputError(errors=errors)

        items, total_count = self.reports.list_for_admin(
            status=clean_status,
            category=clean_category,
            page=page,
            page_size=page_size,
        )
        return AdminViolationReportPageResponse(
            items=[_to_admin_list_item(item) for item in items],
            page=page,
            pageSize=page_size,
            totalCount=total_count,
        )

    def get_admin_detail(self, report_id: UUID) -> AdminViolationReportDetailResponse:
        report = self.reports.get_for_admin(report_id)
        if report is None:
            raise NotFoundError(MSG_REPORT_NOT_FOUND)

        now = utc_now()
        since_utc = now - timedelta(days=SANCTION_LOOKBACK_DAYS)
        resolved_count = self.reports.count_resolved_since(
            report.reported_user_id, since_utc, exclude_report_id=report.id
        )
        other_reports = self.reports.list_other_reports_for_user(
            report.reported_user_id, report.id
        )
        sanctions = self.reports.list_sanctions_for_user(report.reported_user_id)

        if report.status == ViolationReportStatus.RESOLVED:
            in_window = report.resolved_at is not None and as_utc(report.resolved_at) >= since_utc
            suggested = _expected_sanction_for_count(resolved_count + (1 if in_window else 0))
        else:
            suggested = _expected_sanction_for_count(resolved_count + 1)

        reported_reputation = self.reputation.get_summary(report.reported_user_id)
        evidence_rows = [
            (item.id, item.file_name, item.file_ref, as_utc(item.created_at))
            for item in report.evidences
        ]
        response_base = {
            "id": report.id,
            "applicationId": report.application_id,
            "category": cast(ViolationCategoryName, report.category),
            "description": report.description,
            "status": cast(ViolationReportStatusName, report.status),
            "reporter": _to_party_response(report.reporter),
            "reportedUser": ViolationReportedUserResponse(
                **_to_party_response(report.reported_user).model_dump(),
                reputation=reported_reputation,
            ),
            "application": ViolationApplicationSummaryResponse(
                id=report.application.id,
                status=report.application.status,
                requestId=report.application.request.id,
                requestTitle=report.application.request.title,
                subjectName=report.application.request.subject.name,
                createdAtUtc=as_utc(report.application.created_at),
            ),
            "evidenceRequest": report.evidence_request,
            "supplementNote": report.supplement_note,
            "resolution": report.resolution,
            "handledByName": report.handler.full_name if report.handler is not None else None,
            "history": ViolationReportedUserHistoryResponse(
                resolvedCountLast6Months=resolved_count,
                otherReports=[
                    ViolationHistoryReportResponse(
                        id=item.id,
                        category=cast(ViolationCategoryName, item.category),
                        status=cast(ViolationReportStatusName, item.status),
                        resolution=item.resolution,
                        createdAtUtc=as_utc(item.created_at),
                        resolvedAtUtc=as_utc_or_none(item.resolved_at),
                    )
                    for item in other_reports
                ],
                sanctions=[
                    AccountSanctionResponse(
                        id=item.id,
                        reportId=item.report_id,
                        type=cast(StoredSanctionTypeName, item.type),
                        lockedUntilUtc=as_utc_or_none(item.locked_until),
                        reason=item.reason,
                        createdByName=item.creator.full_name,
                        createdAtUtc=as_utc(item.created_at),
                    )
                    for item in sanctions
                ],
            ),
            "suggestedSanction": suggested,
            "createdAtUtc": as_utc(report.created_at),
            "updatedAtUtc": as_utc(report.updated_at),
            "resolvedAtUtc": as_utc_or_none(report.resolved_at),
        }
        # Nhả read transaction trước khi gọi Supabase Storage để ký URL.
        self.reports.rollback()

        signed_urls = self._sign_urls([file_ref for _, _, file_ref, _ in evidence_rows])
        return AdminViolationReportDetailResponse(
            **response_base,
            evidences=[
                ViolationEvidenceResponse(
                    id=evidence_id,
                    fileName=file_name,
                    url=signed_urls.get(file_ref),
                    createdAtUtc=created_at_utc,
                )
                for evidence_id, file_name, file_ref, created_at_utc in evidence_rows
            ],
        )

    def list_messages_for_admin(
        self,
        admin_id: UUID,
        report_id: UUID,
        query: ViolationReportMessagesQuery,
    ) -> ViolationReportMessageListResponse:
        found, rows, has_more = self.reports.list_messages_for_report(
            report_id,
            before=query.before,
            before_id=query.beforeId,
            limit=query.limit,
        )
        if not found:
            raise NotFoundError(MSG_REPORT_NOT_FOUND)
        return ViolationReportMessageListResponse(
            items=[
                ViolationReportMessageItemResponse(
                    id=message.id,
                    senderName=sender_name,
                    content=message.content,
                    sentAtUtc=as_utc(message.sent_at),
                    isMine=message.sender_id == admin_id,
                )
                for message, sender_name in rows
            ],
            hasMore=has_more,
        )

    def request_evidence(
        self,
        admin_id: UUID,
        report_id: UUID,
        body: RequestEvidenceBody,
    ) -> AdminViolationActionResponse:
        report = self._lock_submitted_report(report_id)
        reporter = self.reports.get_user(report.reporter_id)
        now = utc_now()
        report.status = ViolationReportStatus.NEED_MORE_EVIDENCE
        report.evidence_request = body.message
        report.handled_by = admin_id
        report.updated_at = now

        self.audit.record_transition(
            actor_id=admin_id,
            entity="ViolationReport",
            entity_id=report.id,
            action="RequestEvidence",
            from_status=ViolationReportStatus.SUBMITTED,
            to_status=ViolationReportStatus.NEED_MORE_EVIDENCE,
            created_at=now,
        )
        pending_emails = self.notifications.queue_many(
            [report.reporter_id],
            NotificationType.VIOLATION,
            "Báo cáo vi phạm cần bổ sung minh chứng",
            f"Quản trị viên yêu cầu bổ sung minh chứng: {body.message}",
            link=_reports_link(reporter.role_id if reporter is not None else 2),
        )
        self.reports.commit()
        self.notifications.dispatch_emails(pending_emails)
        return _to_action_response(report)

    def dismiss(
        self,
        admin_id: UUID,
        report_id: UUID,
        body: DismissViolationBody,
    ) -> AdminViolationActionResponse:
        report = self._lock_submitted_report(report_id)
        reporter = self.reports.get_user(report.reporter_id)
        now = utc_now()
        report.status = ViolationReportStatus.DISMISSED
        report.resolution = body.reason
        report.handled_by = admin_id
        report.resolved_at = now
        report.updated_at = now

        self.audit.record_transition(
            actor_id=admin_id,
            entity="ViolationReport",
            entity_id=report.id,
            action="Dismiss",
            from_status=ViolationReportStatus.SUBMITTED,
            to_status=ViolationReportStatus.DISMISSED,
            created_at=now,
        )
        pending_emails = self.notifications.queue_many(
            [report.reporter_id],
            NotificationType.VIOLATION,
            "Báo cáo vi phạm đã bị bác bỏ",
            f"Báo cáo vi phạm của bạn đã được xem xét và bác bỏ: {body.reason}",
            link=_reports_link(reporter.role_id if reporter is not None else 2),
        )
        self.reports.commit()
        self.notifications.dispatch_emails(pending_emails)
        return _to_action_response(report)

    def resolve(
        self,
        admin_id: UUID,
        report_id: UUID,
        body: ResolveViolationBody,
    ) -> AdminViolationActionResponse:
        report = self._lock_submitted_report(report_id)
        reported_user = self.reports.lock_user(report.reported_user_id)
        reporter = self.reports.get_user(report.reporter_id)
        assert body.resolution is not None and body.sanctionType is not None

        now = utc_now()
        since_utc = now - timedelta(days=SANCTION_LOOKBACK_DAYS)
        prior_resolved = self.reports.count_resolved_since(
            report.reported_user_id, since_utc, exclude_report_id=report.id
        )
        expected_sanction = _expected_sanction_for_count(prior_resolved + 1)
        if body.sanctionType not in (expected_sanction, SanctionType.PERMANENT_BAN):
            raise InvalidInputError(MSG_WRONG_SANCTION_TIER)

        report.status = ViolationReportStatus.RESOLVED
        report.resolution = body.resolution
        report.handled_by = admin_id
        report.resolved_at = now
        report.updated_at = now

        sanction: AccountSanction | None = None
        if body.sanctionType != SanctionType.NONE:
            locked_until = (
                now + timedelta(days=body.lockDays)
                if body.sanctionType == SanctionType.FEATURE_LOCK and body.lockDays is not None
                else None
            )
            sanction = AccountSanction(
                id=uuid4(),
                user_id=report.reported_user_id,
                report_id=report.id,
                type=body.sanctionType,
                locked_until=locked_until,
                reason=body.resolution,
                created_by=admin_id,
                created_at=now,
            )
            self.reports.add(sanction)

        self.audit.record_transition(
            actor_id=admin_id,
            entity="ViolationReport",
            entity_id=report.id,
            action="Resolve",
            from_status=ViolationReportStatus.SUBMITTED,
            to_status=ViolationReportStatus.RESOLVED,
            created_at=now,
        )
        if sanction is not None:
            self.audit.record_transition(
                actor_id=admin_id,
                entity="AccountSanction",
                entity_id=sanction.id,
                action="ApplySanction",
                from_status=None,
                to_status=sanction.type,
                created_at=now,
            )

        # Xếp thông báo trước khi đặt is_active = False để người bị khóa vĩnh viễn vẫn nhận tin.
        pending_emails = self.notifications.queue_personalized(
            NotificationType.VIOLATION,
            [
                NotificationPayload(
                    recipient_id=report.reporter_id,
                    title="Báo cáo vi phạm đã được xử lý",
                    message=f"Báo cáo vi phạm của bạn đã có kết luận: {body.resolution}",
                    link=_reports_link(reporter.role_id if reporter is not None else 2),
                ),
                NotificationPayload(
                    recipient_id=report.reported_user_id,
                    title="Kết quả xử lý báo cáo vi phạm",
                    message=_sanction_notification_message(
                        body.sanctionType,
                        sanction.locked_until if sanction is not None else None,
                    ),
                    link=_notifications_link(
                        reported_user.role_id if reported_user is not None else 2
                    ),
                ),
            ],
        )

        if body.sanctionType == SanctionType.PERMANENT_BAN and reported_user is not None:
            reported_user.is_active = False

        self.reports.flush()
        self.reputation.recalculate_for_user(report.reported_user_id, now=now)

        self.reports.commit()
        self.notifications.dispatch_emails(pending_emails)
        return _to_action_response(report, sanction)

    def _lock_submitted_report(self, report_id: UUID) -> ViolationReport:
        report = self.reports.lock_for_admin_action(report_id)
        if report is None:
            raise NotFoundError(MSG_REPORT_NOT_FOUND)
        if report.status != ViolationReportStatus.SUBMITTED:
            raise ConflictError(MSG_NOT_SUBMITTED)
        return report

    def _resolve_reported_user_id(self, reporter_id: UUID, application_id: UUID) -> UUID:
        party = self.reports.get_application_with_parties(application_id, reporter_id)
        if party is None:
            raise NotFoundError(MSG_APPLICATION_NOT_FOUND)
        application, parent_id = party
        return parent_id if application.tutor_id == reporter_id else application.tutor_id

    @staticmethod
    def _ensure_can_supplement(
        report: ViolationReport, existing_count: int, adding_count: int
    ) -> None:
        if report.status != ViolationReportStatus.NEED_MORE_EVIDENCE:
            raise ConflictError(MSG_NOT_NEED_MORE_EVIDENCE)
        remaining = MAX_VIOLATION_EVIDENCES - existing_count
        if adding_count > remaining:
            raise _capacity_error(remaining)

    def _upload_all(
        self, report_id: UUID, files: list[ValidatedFile]
    ) -> list[tuple[UUID, str, ValidatedFile]]:
        uploaded: list[tuple[UUID, str, ValidatedFile]] = []
        try:
            for item in files:
                evidence_id = uuid4()
                path = (
                    f"violation-reports/{report_id}/{evidence_id}"
                    f"{STORAGE_EXTENSIONS[item.content_type]}"
                )
                self.storage.upload(path, item.data, item.content_type)
                uploaded.append((evidence_id, path, item))
        except Exception:
            self._delete_quietly([path for _, path, _ in uploaded])
            raise
        return uploaded

    def _sign_urls(self, paths: list[str]) -> dict[str, str]:
        if not paths:
            return {}
        try:
            return self.storage.create_signed_urls(paths, SIGNED_URL_TTL_SECONDS)
        except FileStorageError:
            logger.exception("Không ký được URL minh chứng vi phạm.")
            return {}

    def _delete_quietly(self, paths: list[str]) -> None:
        if not paths:
            return
        try:
            self.storage.delete(paths)
        except FileStorageError:
            logger.exception("Không dọn được tệp minh chứng vi phạm đã tải lên: %s", paths)
