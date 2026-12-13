from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_audit_log_service, require_roles
from app.api.notifications import get_notification_service
from app.api.reviews import get_reputation_flag_service, get_reputation_service
from app.core.constants import ROLE_ADMIN, ROLE_PARENT, ROLE_TUTOR
from app.core.file_storage import FileStorage, get_file_storage
from app.core.file_validation import MAX_EVIDENCE_BYTES, IncomingFile
from app.db.session import get_db
from app.repositories.violation_reports import ViolationReportRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ApiResponse
from app.schemas.violation_reports import (
    AdminViolationActionResponse,
    AdminViolationReportDetailResponse,
    AdminViolationReportPageResponse,
    DismissViolationBody,
    RequestEvidenceBody,
    ResolveViolationBody,
    ViolationReportCreatedResponse,
    ViolationReportDetailResponse,
    ViolationReportMessageListResponse,
    ViolationReportMessagesQuery,
    ViolationReportPageResponse,
)
from app.services.audit_logs import AuditLogService
from app.services.notifications import NotificationService
from app.services.reputation import ReputationService
from app.services.reputation_flags import ReputationFlagService
from app.services.violation_reports import ViolationReportService

router = APIRouter(prefix="/api/violation-reports", tags=["ViolationReports"])

ParticipantUser = Annotated[CurrentUserResponse, Depends(require_roles(ROLE_TUTOR, ROLE_PARENT))]
AdminUser = Annotated[CurrentUserResponse, Depends(require_roles(ROLE_ADMIN))]
ReportViewer = Annotated[
    CurrentUserResponse, Depends(require_roles(ROLE_ADMIN, ROLE_TUTOR, ROLE_PARENT))
]
ReportDetail = AdminViolationReportDetailResponse | ViolationReportDetailResponse


def get_violation_report_service(
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[FileStorage, Depends(get_file_storage)],
    notifications: Annotated[NotificationService, Depends(get_notification_service)],
    audit: Annotated[AuditLogService, Depends(get_audit_log_service)],
    reputation: Annotated[ReputationService, Depends(get_reputation_service)],
    flags: Annotated[ReputationFlagService, Depends(get_reputation_flag_service)],
) -> ViolationReportService:
    return ViolationReportService(
        ViolationReportRepository(db), storage, notifications, audit, reputation, flags
    )


Service = Annotated[ViolationReportService, Depends(get_violation_report_service)]


def _read_uploads(uploads: list[UploadFile] | None) -> list[IncomingFile]:
    incoming: list[IncomingFile] = []
    for upload in uploads or []:
        data = upload.file.read(MAX_EVIDENCE_BYTES + 1)
        if not (upload.filename or "").strip() and not data:
            continue
        incoming.append(IncomingFile(file_name=upload.filename or "", data=data))
    return incoming


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[ViolationReportCreatedResponse],
)
def create_violation_report(
    current_user: ParticipantUser,
    service: Service,
    applicationId: Annotated[UUID, Form()],
    category: Annotated[str | None, Form()] = None,
    description: Annotated[str | None, Form()] = None,
    files: Annotated[list[UploadFile] | None, File()] = None,
) -> ApiResponse[ViolationReportCreatedResponse]:
    result = service.create(
        current_user.userId,
        applicationId,
        category,
        description,
        _read_uploads(files),
    )
    return ApiResponse[ViolationReportCreatedResponse].ok(result)


@router.get("", response_model=ApiResponse[AdminViolationReportPageResponse])
def list_violation_reports_for_admin(
    current_user: AdminUser,
    service: Service,
    status: str | None = None,
    category: str | None = None,
    page: Annotated[int, Query(ge=1, le=2_147_483_647)] = 1,
    pageSize: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ApiResponse[AdminViolationReportPageResponse]:
    del current_user
    return ApiResponse[AdminViolationReportPageResponse].ok(
        service.list_for_admin(
            status=status,
            category=category,
            page=page,
            page_size=pageSize,
        )
    )


@router.get("/mine", response_model=ApiResponse[ViolationReportPageResponse])
def list_my_violation_reports(
    current_user: ParticipantUser,
    service: Service,
    page: Annotated[int, Query(ge=1, le=2_147_483_647)] = 1,
    pageSize: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ApiResponse[ViolationReportPageResponse]:
    result = service.list_mine(current_user.userId, page=page, page_size=pageSize)
    return ApiResponse[ViolationReportPageResponse].ok(result)


@router.get("/{report_id}", response_model=ApiResponse[ReportDetail])
def get_violation_report_detail(
    report_id: UUID, current_user: ReportViewer, service: Service
) -> ApiResponse[ReportDetail]:
    if current_user.role == ROLE_ADMIN:
        return ApiResponse[ReportDetail].ok(service.get_admin_detail(report_id))
    return ApiResponse[ReportDetail].ok(service.get_detail(current_user.userId, report_id))


@router.get(
    "/{report_id}/messages",
    response_model=ApiResponse[ViolationReportMessageListResponse],
)
def list_violation_report_messages(
    report_id: UUID,
    query: Annotated[ViolationReportMessagesQuery, Query()],
    current_user: AdminUser,
    service: Service,
) -> ApiResponse[ViolationReportMessageListResponse]:
    return ApiResponse[ViolationReportMessageListResponse].ok(
        service.list_messages_for_admin(current_user.userId, report_id, query)
    )


@router.post("/{report_id}/supplement", response_model=ApiResponse[ViolationReportCreatedResponse])
def supplement_violation_report(
    report_id: UUID,
    current_user: ParticipantUser,
    service: Service,
    note: Annotated[str | None, Form()] = None,
    files: Annotated[list[UploadFile] | None, File()] = None,
) -> ApiResponse[ViolationReportCreatedResponse]:
    result = service.supplement(
        current_user.userId,
        report_id,
        note,
        _read_uploads(files),
    )
    return ApiResponse[ViolationReportCreatedResponse].ok(result)


@router.post(
    "/{report_id}/request-evidence",
    response_model=ApiResponse[AdminViolationActionResponse],
)
def request_violation_evidence(
    report_id: UUID,
    body: RequestEvidenceBody,
    current_user: AdminUser,
    service: Service,
) -> ApiResponse[AdminViolationActionResponse]:
    return ApiResponse[AdminViolationActionResponse].ok(
        service.request_evidence(current_user.userId, report_id, body)
    )


@router.post(
    "/{report_id}/dismiss",
    response_model=ApiResponse[AdminViolationActionResponse],
)
def dismiss_violation_report(
    report_id: UUID,
    body: DismissViolationBody,
    current_user: AdminUser,
    service: Service,
) -> ApiResponse[AdminViolationActionResponse]:
    return ApiResponse[AdminViolationActionResponse].ok(
        service.dismiss(current_user.userId, report_id, body)
    )


@router.post(
    "/{report_id}/resolve",
    response_model=ApiResponse[AdminViolationActionResponse],
)
def resolve_violation_report(
    report_id: UUID,
    body: ResolveViolationBody,
    current_user: AdminUser,
    service: Service,
) -> ApiResponse[AdminViolationActionResponse]:
    return ApiResponse[AdminViolationActionResponse].ok(
        service.resolve(current_user.userId, report_id, body)
    )
