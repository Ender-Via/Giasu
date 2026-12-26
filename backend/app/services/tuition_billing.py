from datetime import date, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError

from app.core.clock import VIETNAM_TIMEZONE, utc_now
from app.core.constants import NotificationType
from app.db.models import TuitionInvoice
from app.repositories.tuition_invoices import TuitionInvoiceRepository
from app.services.notifications import NotificationPayload, NotificationService
from app.services.tuition_invoices import (
    format_period_label,
    format_vnd,
    tutor_tuition_class_label,
    vn_month_utc_bounds,
)

DEFAULT_BILLING_BATCH_SIZE = 100
DUE_DAY_OF_MONTH = 7


def _append_tuition_notifications(
    payloads: list[NotificationPayload],
    *,
    parent_id,
    tutor_id,
    title: str,
    parent_message: str,
    tutor_message: str,
) -> None:
    payloads.append(
        NotificationPayload(
            recipient_id=parent_id,
            title=title,
            message=parent_message,
            link="/parent/payments",
        )
    )
    payloads.append(
        NotificationPayload(
            recipient_id=tutor_id,
            title=title,
            message=tutor_message,
            link="/tutor/tuition",
        )
    )


def previous_month_billing_window(now: datetime) -> tuple[date, date, datetime, datetime]:
    """Tính tháng liền trước và hạn thanh toán ngày 7 theo giờ Việt Nam."""
    now_vn = now.astimezone(VIETNAM_TIMEZONE)
    current_month_start = date(now_vn.year, now_vn.month, 1)
    period_month = (current_month_start - timedelta(days=1)).replace(day=1)
    due_date = date(current_month_start.year, current_month_start.month, DUE_DAY_OF_MONTH)
    period_start_utc, period_end_utc = vn_month_utc_bounds(period_month)
    return period_month, due_date, period_start_utc, period_end_utc


class TuitionBillingService:
    """Tác vụ định kỳ tổng hợp kỳ học phí và nhắc quá hạn (FR-24, FR-26, BR-17, D15, D28)."""

    def __init__(
        self,
        invoices: TuitionInvoiceRepository,
        notifications: NotificationService,
    ) -> None:
        self.invoices = invoices
        self.notifications = notifications

    def generate_monthly_invoices(
        self, *, batch_size: int = DEFAULT_BILLING_BATCH_SIZE, roadmap_id: UUID | None = None
    ) -> int:
        if batch_size < 1:
            raise ValueError("batch_size phải lớn hơn 0.")

        # Chốt mốc thời gian một lần trước vòng lặp để mọi lô dùng chung một kỳ đối soát.
        now = utc_now()
        period_month, due_date, period_start_utc, period_end_utc = (
            previous_month_billing_window(now)
        )
        created_count = 0
        while True:
            roadmaps = self.invoices.lock_billable_roadmaps(
                roadmap_id=roadmap_id,
                period_month=period_month,
                period_start_utc=period_start_utc,
                period_end_utc=period_end_utc,
                limit=batch_size,
            )
            if not roadmaps:
                break

            session_counts = self.invoices.count_completed_sessions_by_roadmap(
                [roadmap.id for roadmap in roadmaps],
                period_start_utc=period_start_utc,
                period_end_utc=period_end_utc,
            )
            period_label = format_period_label(period_month)
            due_label = due_date.strftime("%d/%m/%Y")

            payloads: list[NotificationPayload] = []
            created_in_batch = 0
            for roadmap in roadmaps:
                session_count = session_counts.get(roadmap.id, 0)
                if session_count < 1:
                    continue
                amount = session_count * roadmap.fee_per_session
                invoice = TuitionInvoice(
                    id=uuid4(),
                    roadmap_id=roadmap.id,
                    period_month=period_month,
                    session_count=session_count,
                    amount=amount,
                    due_date=due_date,
                    status="Unpaid",
                    created_at=now,
                    updated_at=now,
                )
                try:
                    with self.invoices.begin_nested():
                        self.invoices.add_invoice(invoice)
                except IntegrityError:
                    # Chỉ bỏ qua trường hợp kỳ đã được tạo đồng thời. Lỗi khác phải báo
                    # thất bại cho worker để tránh bỏ sót cả lô mà Actions vẫn báo thành công.
                    if not self.invoices.has_invoice(roadmap.id, period_month):
                        raise
                    continue

                created_in_batch += 1
                period_title = f"Kỳ học phí tháng {period_label}"
                summary = (
                    f"{session_count} buổi, tổng {format_vnd(amount)} "
                    f"(hạn thanh toán {due_label})."
                )
                _append_tuition_notifications(
                    payloads,
                    parent_id=roadmap.parent_id,
                    tutor_id=roadmap.tutor_id,
                    title=f"Có kỳ học phí tháng {period_label}",
                    parent_message=(
                        f"{period_title} môn {roadmap.subject.name} cho học sinh "
                        f"{roadmap.student.full_name}: {summary}"
                    ),
                    tutor_message=f"{period_title} {tutor_tuition_class_label(roadmap)}: {summary}",
                )

            if created_in_batch == 0:
                self.invoices.rollback()
                break

            pending_emails = self.notifications.queue_personalized(
                NotificationType.TUITION,
                payloads,
            )
            self.invoices.commit()
            self.notifications.dispatch_emails(pending_emails)
            created_count += created_in_batch

            if len(roadmaps) < batch_size:
                break

        return created_count

    def mark_overdue_invoices(self, *, batch_size: int = DEFAULT_BILLING_BATCH_SIZE) -> int:
        if batch_size < 1:
            raise ValueError("batch_size phải lớn hơn 0.")

        now = utc_now()
        today_vn = now.astimezone(VIETNAM_TIMEZONE).date()
        overdue_count = 0
        while True:
            invoices = self.invoices.lock_due_overdue_invoices(
                today_vn=today_vn,
                limit=batch_size,
            )
            if not invoices:
                break

            overdue_ids = self.invoices.mark_many_overdue(
                [invoice.id for invoice in invoices],
                today_vn=today_vn,
                now=now,
            )
            if not overdue_ids:
                self.invoices.rollback()
                break

            payloads: list[NotificationPayload] = []
            for invoice in invoices:
                if invoice.id not in overdue_ids:
                    continue
                roadmap = invoice.roadmap
                period_label = format_period_label(invoice.period_month)
                due_label = invoice.due_date.strftime("%d/%m/%Y")
                period_title = f"Kỳ học phí tháng {period_label}"
                overdue = (
                    f"({format_vnd(invoice.amount)}) đã quá hạn thanh toán từ ngày {due_label}."
                )
                _append_tuition_notifications(
                    payloads,
                    parent_id=roadmap.parent_id,
                    tutor_id=roadmap.tutor_id,
                    title=f"Học phí tháng {period_label} đã quá hạn",
                    parent_message=(
                        f"{period_title} môn {roadmap.subject.name} cho học sinh "
                        f"{roadmap.student.full_name} {overdue}"
                    ),
                    tutor_message=f"{period_title} {tutor_tuition_class_label(roadmap)} {overdue}",
                )

            pending_emails = self.notifications.queue_personalized(
                NotificationType.TUITION,
                payloads,
            )
            self.invoices.commit()
            self.notifications.dispatch_emails(pending_emails)
            overdue_count += len(overdue_ids)

            if len(invoices) < batch_size:
                break

        return overdue_count
