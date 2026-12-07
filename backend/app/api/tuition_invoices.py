from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_audit_log_service
from app.api.learning_roadmaps import ParentUser, Participant, TutorUser
from app.api.notifications import get_notification_service
from app.db.session import get_db
from app.repositories.tuition_invoices import TuitionInvoiceRepository
from app.schemas.common import ApiResponse
from app.schemas.tuition_invoices import (
    ConfirmPaymentResult,
    CreatePaymentRequest,
    PaymentCreated,
    TuitionInvoiceDetail,
    TuitionInvoicePage,
    TuitionInvoiceQuery,
)
from app.services.audit_logs import AuditLogService
from app.services.notifications import NotificationService
from app.services.tuition_invoices import TuitionInvoiceService

router = APIRouter(prefix="/api/tuition-invoices", tags=["Tuition Invoices"])


def get_tuition_invoice_service(
    db: Annotated[Session, Depends(get_db)],
    audit: Annotated[AuditLogService, Depends(get_audit_log_service)],
    notifications: Annotated[NotificationService, Depends(get_notification_service)],
) -> TuitionInvoiceService:
    return TuitionInvoiceService(TuitionInvoiceRepository(db), audit, notifications)


Service = Annotated[TuitionInvoiceService, Depends(get_tuition_invoice_service)]


@router.get("/mine")
def list_my_tuition_invoices(
    query: Annotated[TuitionInvoiceQuery, Query()], user: Participant, service: Service
) -> ApiResponse[TuitionInvoicePage]:
    return ApiResponse[TuitionInvoicePage].ok(service.list_mine(user, query))


@router.get("/{id}")
def get_tuition_invoice_detail(
    id: UUID, user: Participant, service: Service
) -> ApiResponse[TuitionInvoiceDetail]:
    return ApiResponse[TuitionInvoiceDetail].ok(service.get_detail(id, user))


@router.post("/{id}/payments", status_code=status.HTTP_201_CREATED)
def record_tuition_payment(
    id: UUID, body: CreatePaymentRequest, user: ParentUser, service: Service
) -> ApiResponse[PaymentCreated]:
    return ApiResponse[PaymentCreated].ok(service.record_payment(id, user, body))


@router.post("/{id}/confirm-payment")
def confirm_tuition_payment(
    id: UUID, user: TutorUser, service: Service
) -> ApiResponse[ConfirmPaymentResult]:
    return ApiResponse[ConfirmPaymentResult].ok(service.confirm_payment(id, user))
