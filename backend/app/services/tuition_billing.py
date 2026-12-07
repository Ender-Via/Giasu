from datetime import date, datetime, timedelta
from uuid import uuid4

from sqlalchemy.exc import IntegrityError

from app.core.clock import VIETNAM_TIMEZONE, utc_now
from app.core.constants import NotificationType
from app.db.models import TuitionInvoice
from app.repositories.tuition_invoices import TuitionInvoiceRepository
from app.services.notifications import NotificationPayload, NotificationService
from app.services.tuition_invoices import format_period_label, format_vnd, vn_month_utc_bounds

DEFAULT_BILLING_BATCH_SIZE = 100
DUE_DAY_OF_MONTH = 7


def previous_month_billing_window(now: datetime) -> tuple[date, date, datetime, datetime]:
    """Tính tháng liền trước và hạn thanh toán ngày 7 theo giờ Việt Nam."""
    now_vn = now.astimezone(VIETNAM_TIMEZONE)
    current_month_start = date(now_vn.year, now_vn.month, 1)
    period_month = (current_month_start - timedelta(days=1)).replace(day=1)
    due_date = date(current_month_start.year, current_month_start.month, DUE_DAY_OF_MONTH)
    period_start_utc, period_end_utc = vn_month_utc_bounds(period_month)
    return period_month, due_date, period_start_utc, period_end_utc


class TuitionBillingService:
    """Tác vụ định kỳ tổng hợp kỳ học phí theo tháng (FR-24, BR-17, D15, D28)."""

    def __init__(
        self,
        invoices: TuitionInvoiceRepository,
        notifications: NotificationService,
    ) -> None:
        self.invoices = invoices
        self.notifications = notifications

    def generate_monthly_invoices(self, *, batch_size: int = DEFAULT_BILLING_BATCH_SIZE) -> int:
        if batch_size < 1:
            raise ValueError("batch_size phải lớn hơn 0.")

        created_count = 0
        while True:
            now = utc_now()
            period_month, due_date, period_start_utc, period_end_utc = (
                previous_month_billing_window(now)
            )
            roadmaps = self.invoices.lock_billable_roadmaps(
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
                    continue

                created_in_batch += 1
                summary = (
                    f"Kỳ học phí tháng {period_label} môn {roadmap.subject.name} cho học sinh "
                    f"{roadmap.student.full_name}: {session_count} buổi, tổng "
                    f"{format_vnd(amount)} (hạn thanh toán {due_label})."
                )
                payloads.append(
                    NotificationPayload(
                        recipient_id=roadmap.parent_id,
                        title=f"Có kỳ học phí tháng {period_label}",
                        message=summary,
                        link="/parent/payments",
                    )
                )
                payloads.append(
                    NotificationPayload(
                        recipient_id=roadmap.tutor_id,
                        title=f"Có kỳ học phí tháng {period_label}",
                        message=summary,
                        link="/tutor/tuition",
                    )
                )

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
