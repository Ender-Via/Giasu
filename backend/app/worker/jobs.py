from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.email_sender import EmailSender
from app.repositories.notifications import NotificationRepository
from app.repositories.request_expiry import RequestExpiryRepository
from app.repositories.tuition_invoices import TuitionInvoiceRepository
from app.services.notifications import NotificationService
from app.services.request_expiry import RequestExpiryService
from app.services.tuition_billing import TuitionBillingService

HOURLY_INTERVAL_SECONDS = 3600


@dataclass(frozen=True)
class PeriodicJob:
    name: str
    interval_seconds: int
    handler: Callable[[Session, EmailSender], int]


def run_request_expiry_job(db: Session, email_sender: EmailSender) -> int:
    notifications = NotificationService(NotificationRepository(db), email_sender)
    service = RequestExpiryService(RequestExpiryRepository(db), notifications)
    return service.remind_expired_requests()


def run_tuition_monthly_invoice_job(db: Session, email_sender: EmailSender) -> int:
    notifications = NotificationService(NotificationRepository(db), email_sender)
    service = TuitionBillingService(TuitionInvoiceRepository(db), notifications)
    return service.generate_monthly_invoices()


def build_default_jobs() -> tuple[PeriodicJob, ...]:
    """Danh sách tác vụ định kỳ theo D15; các sprint sau đăng ký thêm tại đây."""
    return (
        PeriodicJob(
            name="request-expiry-reminder",
            interval_seconds=HOURLY_INTERVAL_SECONDS,
            handler=run_request_expiry_job,
        ),
        PeriodicJob(
            name="tuition-monthly-invoice",
            interval_seconds=HOURLY_INTERVAL_SECONDS,
            handler=run_tuition_monthly_invoice_job,
        ),
    )
