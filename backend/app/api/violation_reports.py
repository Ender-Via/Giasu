from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_audit_log_service, require_roles
from app.api.notifications import get_notification_service
from app.core.constants import ROLE_PARENT, ROLE_TUTOR
from app.core.file_storage import FileStorage, get_file_storage
from app.core.file_validation import MAX_EVIDENCE_BYTES, IncomingFile
from app.db.session import get_db
from app.repositories.violation_reports import ViolationReportRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ApiResponse
from app.schemas.violation_reports import (
    ViolationReportCreatedResponse,
    ViolationReportDetailResponse,
    ViolationReportPageResponse,
)
from app.services.audit_logs import AuditLogService
from app.services.notifications import NotificationService
from app.services.violation_reports import ViolationReportService

router = APIRouter(prefix="/api/violation-reports", tags=["ViolationReports"])

ParticipantUser = Annotated[CurrentUserResponse, Depends(require_roles(ROLE_TUTOR, ROLE_PARENT))]


def get_violation_report_service(
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[FileStorage, Depends(get_file_storage)],
    notifications: Annotated[NotificationService, Depends(get_notification_service)],
    audit: Annotated[AuditLogService, Depends(get_audit_log_service)],
) -> ViolationReportService:
    return ViolationReportService(
        ViolationReportRepository(db), storage, notifications, audit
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


@router.get("/mine", response_model=ApiResponse[ViolationReportPageResponse])
def list_my_violation_reports(
    current_user: ParticipantUser,
    service: Service,
    page: Annotated[int, Query(ge=1)] = 1,
    pageSize: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ApiResponse[ViolationReportPageResponse]:
    result = service.list_mine(current_user.userId, page=page, page_size=pageSize)
    return ApiResponse[ViolationReportPageResponse].ok(result)


@router.get("/{report_id}", response_model=ApiResponse[ViolationReportDetailResponse])
def get_violation_report_detail(
    report_id: UUID, current_user: ParticipantUser, service: Service
) -> ApiResponse[ViolationReportDetailResponse]:
    result = service.get_detail(current_user.userId, report_id)
    return ApiResponse[ViolationReportDetailResponse].ok(result)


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
