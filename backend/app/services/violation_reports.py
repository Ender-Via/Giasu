import logging
from typing import cast
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError

from app.core.clock import as_utc, as_utc_or_none, utc_now
from app.core.constants import NotificationType, ViolationReportStatus
from app.core.file_storage import SIGNED_URL_TTL_SECONDS, FileStorage, FileStorageError
from app.core.file_validation import (
    STORAGE_EXTENSIONS,
    IncomingFile,
    ValidatedFile,
    validate_evidence_file,
)
from app.db.models import ViolationEvidence, ViolationReport
from app.repositories.violation_reports import ViolationReportRepository
from app.schemas.violation_reports import (
    MAX_VIOLATION_EVIDENCES,
    MSG_INVALID_CATEGORY,
    MSG_INVALID_DESCRIPTION,
    MSG_INVALID_SUPPLEMENT_NOTE,
    MSG_TOO_MANY_FILES,
    ViolationCategoryName,
    ViolationEvidenceResponse,
    ViolationReportCreatedResponse,
    ViolationReportDetailResponse,
    ViolationReportListItemResponse,
    ViolationReportPageResponse,
    ViolationReportStatusName,
    validate_category,
    validate_description,
    validate_supplement_note,
)
from app.services.audit_logs import AuditLogService
from app.services.errors import ConflictError, InvalidInputError, NotFoundError
from app.services.notifications import NotificationService

logger = logging.getLogger(__name__)

MSG_APPLICATION_NOT_FOUND = "Không tìm thấy phiếu ứng tuyển."
MSG_REPORT_NOT_FOUND = "Không tìm thấy báo cáo vi phạm."
MSG_DUPLICATE_ACTIVE_REPORT = "Bạn đã có báo cáo đang xử lý cho phiếu này."
MSG_NOT_NEED_MORE_EVIDENCE = "Báo cáo không ở trạng thái cần bổ sung."

_CATEGORY_LABELS = {
    "Fraud": "Lừa đảo, đòi phí",
    "NoShow": "Không đến buổi học",
    "Harassment": "Quấy rối",
    "Payment": "Tranh chấp tiền",
    "Other": "Khác",
}


def _capacity_error(remaining: int) -> ConflictError:
    return ConflictError(
        f"Mỗi báo cáo tối đa {MAX_VIOLATION_EVIDENCES} tệp minh chứng; "
        f"báo cáo này chỉ thêm được {max(remaining, 0)} tệp nữa."
    )


def _validate_files(
    files: list[IncomingFile], *, enforce_max_as_bad_request: bool
) -> list[ValidatedFile]:
    errors: list[str] = []
    if enforce_max_as_bad_request and len(files) > MAX_VIOLATION_EVIDENCES:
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


class ViolationReportService:
    def __init__(
        self,
        reports: ViolationReportRepository,
        storage: FileStorage,
        notifications: NotificationService,
        audit: AuditLogService,
    ) -> None:
        self.reports = reports
        self.storage = storage
        self.notifications = notifications
        self.audit = audit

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

        if len(files) > MAX_VIOLATION_EVIDENCES:
            errors.append(MSG_TOO_MANY_FILES)

        validated_files: list[ValidatedFile] = []
        for incoming in files:
            validated, file_error = validate_evidence_file(incoming)
            if validated is not None:
                validated_files.append(validated)
            elif file_error is not None:
                errors.append(file_error)

        if errors or clean_category is None or clean_description is None:
            raise InvalidInputError(errors=errors)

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

        signed_urls = self._sign_urls([item.file_ref for item in report.evidences])
        resolution = (
            report.resolution
            if report.status
            in (ViolationReportStatus.RESOLVED, ViolationReportStatus.DISMISSED)
            else None
        )
        return ViolationReportDetailResponse(
            id=report.id,
            applicationId=report.application_id,
            category=cast(ViolationCategoryName, report.category),
            description=report.description,
            status=cast(ViolationReportStatusName, report.status),
            reportedUserName=report.reported_user.full_name,
            evidences=[
                ViolationEvidenceResponse(
                    id=item.id,
                    fileName=item.file_name,
                    url=signed_urls.get(item.file_ref, ""),
                    createdAtUtc=as_utc(item.created_at),
                )
                for item in report.evidences
            ],
            evidenceRequest=report.evidence_request,
            supplementNote=report.supplement_note,
            resolution=resolution,
            createdAtUtc=as_utc(report.created_at),
            updatedAtUtc=as_utc(report.updated_at),
            resolvedAtUtc=as_utc_or_none(report.resolved_at),
        )

    def supplement(
        self,
        reporter_id: UUID,
        report_id: UUID,
        note: str | None,
        files: list[IncomingFile],
    ) -> ViolationReportCreatedResponse:
        clean_note = validate_supplement_note(note)
        if clean_note is None:
            errors = [MSG_INVALID_SUPPLEMENT_NOTE]
            for incoming in files:
                _, file_error = validate_evidence_file(incoming)
                if file_error is not None:
                    errors.append(file_error)
            raise InvalidInputError(errors=errors)

        validated_files = _validate_files(files, enforce_max_as_bad_request=False)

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
