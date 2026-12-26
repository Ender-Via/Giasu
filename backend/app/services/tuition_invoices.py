from datetime import date, datetime, timedelta, timezone
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError

from app.core.clock import VIETNAM_TIMEZONE, as_utc, as_utc_or_none, utc_now
from app.core.constants import ROLE_TUTOR, NotificationType
from app.db.models import ClassSession, LearningRoadmap, Payment, TuitionInvoice
from app.repositories.tuition_invoices import TuitionInvoiceRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.tuition_invoices import (
    CompletedSessionSummary,
    ConfirmPaymentResult,
    CreatePaymentRequest,
    InvoiceCounterpart,
    InvoiceStatus,
    PaymentCreated,
    PaymentMethod,
    PaymentSummary,
    TuitionInvoiceDetail,
    TuitionInvoiceItem,
    TuitionInvoicePage,
    TuitionInvoiceQuery,
)
from app.services.audit_logs import AuditLogService
from app.services.errors import ConflictError, NotFoundError
from app.services.notifications import NotificationService

NOT_FOUND = "Không tìm thấy kỳ học phí."
ALREADY_PAID = "Kỳ học phí này đã được ghi nhận thanh toán."
PAYMENT_NOT_FOUND = "Kỳ học phí chưa có ghi nhận thanh toán từ phụ huynh."
PAYMENT_ALREADY_CONFIRMED = "Giao dịch này đã được xác nhận nhận tiền trước đó."


def vn_month_utc_bounds(period_month: date) -> tuple[datetime, datetime]:
    """Đổi khoảng [đầu tháng, đầu tháng sau) theo giờ Việt Nam sang mốc UTC."""
    month_start = period_month.replace(day=1)
    next_month = (month_start + timedelta(days=32)).replace(day=1)
    start_vn = datetime(month_start.year, month_start.month, 1, 0, 0, tzinfo=VIETNAM_TIMEZONE)
    end_vn = datetime(next_month.year, next_month.month, 1, 0, 0, tzinfo=VIETNAM_TIMEZONE)
    return start_vn.astimezone(timezone.utc), end_vn.astimezone(timezone.utc)


def format_vnd(amount: int) -> str:
    return f"{amount:,}".replace(",", ".") + " đ"


def format_period_label(period_month: date) -> str:
    return f"{period_month.month:02d}/{period_month.year}"


def tutor_tuition_class_label(roadmap: LearningRoadmap) -> str:
    return (
        f"môn {roadmap.subject.name} lớp {roadmap.student.grade_level} "
        f"của phụ huynh {roadmap.parent.user.full_name}"
    )


def _payment_summary(payment: Payment) -> PaymentSummary:
    return PaymentSummary(
        id=payment.id,
        amount=payment.amount,
        method=payment.method,  # type: ignore[arg-type]
        transactionCode=payment.transaction_code,
        paidAtUtc=as_utc(payment.paid_at),
        confirmedByTutorAtUtc=as_utc_or_none(payment.confirmed_by_tutor_at),
    )


def _invoice_item(invoice: TuitionInvoice, *, is_tutor: bool) -> TuitionInvoiceItem:
    roadmap = invoice.roadmap
    counterpart = roadmap.parent if is_tutor else roadmap.tutor
    return TuitionInvoiceItem(
        id=invoice.id,
        roadmapId=invoice.roadmap_id,
        periodMonth=invoice.period_month,
        sessionCount=invoice.session_count,
        feePerSession=roadmap.fee_per_session,
        amount=invoice.amount,
        dueDate=invoice.due_date,
        status=invoice.status,  # type: ignore[arg-type]
        studentName=None if is_tutor else roadmap.student.full_name,
        studentGradeLevel=roadmap.student.grade_level,
        subjectName=roadmap.subject.name,
        counterpart=InvoiceCounterpart(fullName=counterpart.user.full_name),
        payment=_payment_summary(invoice.payment) if invoice.payment is not None else None,
        createdAtUtc=as_utc(invoice.created_at),
    )


def _session_summary(session: ClassSession) -> CompletedSessionSummary:
    return CompletedSessionSummary(
        id=session.id,
        scheduledStartAtUtc=as_utc(session.scheduled_start_at),
        scheduledEndAtUtc=as_utc(session.scheduled_end_at),
        taughtContent=session.taught_content,
        confirmedAtUtc=as_utc_or_none(session.confirmed_at),
    )


class TuitionInvoiceService:
    """Nghiệp vụ xem kỳ học phí, ghi nhận và xác nhận thanh toán (FR-24, FR-25, BR-17, BR-18)."""

    def __init__(
        self,
        invoices: TuitionInvoiceRepository,
        audit: AuditLogService,
        notifications: NotificationService,
    ) -> None:
        self.invoices = invoices
        self.audit = audit
        self.notifications = notifications

    def list_mine(
        self, user: CurrentUserResponse, query: TuitionInvoiceQuery
    ) -> TuitionInvoicePage:
        is_tutor = user.role == ROLE_TUTOR
        items, total = self.invoices.list_mine(user.userId, is_tutor=is_tutor, query=query)
        return TuitionInvoicePage(
            items=[_invoice_item(item, is_tutor=is_tutor) for item in items],
            page=query.page,
            pageSize=query.pageSize,
            totalCount=total,
        )

    def get_detail(self, invoice_id: UUID, user: CurrentUserResponse) -> TuitionInvoiceDetail:
        is_tutor = user.role == ROLE_TUTOR
        invoice = self.invoices.get_for_participant(invoice_id, user.userId, is_tutor=is_tutor)
        if invoice is None:
            raise NotFoundError(NOT_FOUND)
        start_utc, end_utc = vn_month_utc_bounds(invoice.period_month)
        sessions = self.invoices.list_completed_sessions_for_period(
            invoice.roadmap_id, start_utc=start_utc, end_utc=end_utc
        )
        base = _invoice_item(invoice, is_tutor=is_tutor)
        return TuitionInvoiceDetail(
            **base.model_dump(),
            completedSessions=[_session_summary(session) for session in sessions],
        )

    def record_payment(
        self, invoice_id: UUID, user: CurrentUserResponse, body: CreatePaymentRequest
    ) -> PaymentCreated:
        invoice = self.invoices.lock_for_parent(invoice_id, user.userId)
        if invoice is None:
            raise NotFoundError(NOT_FOUND)

        previous_status: InvoiceStatus = invoice.status  # type: ignore[assignment]
        existing_payment = self.invoices.get_payment_by_invoice_id(invoice.id)
        if previous_status == "Paid" or existing_payment is not None:
            raise ConflictError(ALREADY_PAID)

        now = utc_now()
        if not self.invoices.mark_paid(invoice.id, now):
            raise ConflictError(ALREADY_PAID)

        payment = Payment(
            id=uuid4(),
            invoice_id=invoice.id,
            amount=invoice.amount,
            method=body.method,
            transaction_code=body.transactionCode,
            recorded_by=user.userId,
            paid_at=now,
            confirmed_by_tutor_at=None,
        )
        try:
            with self.invoices.begin_nested():
                self.invoices.add_payment(payment)
        except IntegrityError as error:
            self.invoices.rollback()
            raise ConflictError(ALREADY_PAID) from error

        self.audit.record_transition(
            actor_id=user.userId,
            entity="TuitionInvoice",
            entity_id=invoice.id,
            action="RecordPayment",
            from_status=previous_status,
            to_status="Paid",
            created_at=now,
        )
        roadmap = invoice.roadmap
        pending = self.notifications.queue_many(
            [roadmap.tutor_id],
            NotificationType.TUITION,
            "Phụ huynh đã ghi nhận thanh toán",
            f"Phụ huynh đã ghi nhận thanh toán {format_vnd(invoice.amount)} học phí tháng "
            f"{format_period_label(invoice.period_month)} {tutor_tuition_class_label(roadmap)}. "
            "Vui lòng đối chiếu và xác nhận khi nhận được tiền.",
            link="/tutor/tuition",
        )
        self.invoices.commit()
        self.notifications.dispatch_emails(pending)

        method: PaymentMethod = payment.method  # type: ignore[assignment]
        return PaymentCreated(
            id=payment.id,
            invoiceId=payment.invoice_id,
            amount=payment.amount,
            method=method,
            transactionCode=payment.transaction_code,
            paidAtUtc=as_utc(payment.paid_at),
            confirmedByTutorAtUtc=None,
        )

    def confirm_payment(self, invoice_id: UUID, user: CurrentUserResponse) -> ConfirmPaymentResult:
        invoice = self.invoices.lock_for_tutor(invoice_id, user.userId)
        if invoice is None:
            raise NotFoundError(NOT_FOUND)

        payment = self.invoices.get_payment_by_invoice_id(invoice.id)
        if payment is None:
            raise ConflictError(PAYMENT_NOT_FOUND)

        now = utc_now()
        if payment.confirmed_by_tutor_at is not None or not self.invoices.confirm_payment(
            invoice.id, now
        ):
            raise ConflictError(PAYMENT_ALREADY_CONFIRMED)

        self.audit.record_transition(
            actor_id=user.userId,
            entity="TuitionInvoice",
            entity_id=invoice.id,
            action="ConfirmPayment",
            from_status="Paid",
            to_status="Paid",
            created_at=now,
        )
        roadmap = invoice.roadmap
        pending = self.notifications.queue_many(
            [roadmap.parent_id],
            NotificationType.TUITION,
            "Gia sư đã xác nhận nhận học phí",
            f"Gia sư đã xác nhận đã nhận {format_vnd(payment.amount)} học phí tháng "
            f"{format_period_label(invoice.period_month)} môn {roadmap.subject.name} cho học sinh "
            f"{roadmap.student.full_name}.",
            link="/parent/payments",
        )
        self.invoices.commit()
        self.notifications.dispatch_emails(pending)

        return ConfirmPaymentResult(
            id=payment.id,
            invoiceId=invoice.id,
            confirmedByTutorAtUtc=as_utc(now),
        )
