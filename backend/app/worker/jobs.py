from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.email_sender import EmailSender
from app.repositories.notifications import NotificationRepository
from app.repositories.progress_reports import ProgressReportRepository
from app.repositories.reputation import ReputationRepository
from app.repositories.request_expiry import RequestExpiryRepository
from app.repositories.session_jobs import SessionJobRepository
from app.repositories.tuition_invoices import TuitionInvoiceRepository
from app.services.notifications import NotificationService
from app.services.progress_reports import ProgressReportService
from app.services.reputation import ReputationService
from app.services.request_expiry import RequestExpiryService
from app.services.session_jobs import SessionJobService
from app.services.tuition_billing import TuitionBillingService

HOURLY_INTERVAL_SECONDS = 3600
DAILY_INTERVAL_SECONDS = 86400


@dataclass(frozen=True)
class PeriodicJob:
    name: str
    interval_seconds: int
    handler: Callable[[Session, EmailSender], int]


def run_request_expiry_job(db: Session, email_sender: EmailSender) -> int:
    notifications = NotificationService(NotificationRepository(db), email_sender)
    service = RequestExpiryService(RequestExpiryRepository(db), notifications)
    return service.remind_expired_requests()


def run_session_upcoming_reminder_job(db: Session, email_sender: EmailSender) -> int:
    notifications = NotificationService(NotificationRepository(db), email_sender)
    service = SessionJobService(SessionJobRepository(db), notifications)
    return service.remind_upcoming_sessions()


def run_session_auto_confirm_job(db: Session, email_sender: EmailSender) -> int:
    notifications = NotificationService(NotificationRepository(db), email_sender)
    service = SessionJobService(SessionJobRepository(db), notifications)
    return service.auto_confirm_sessions()


def run_weekly_progress_report_job(db: Session, email_sender: EmailSender) -> int:
    notifications = NotificationService(NotificationRepository(db), email_sender)
    service = ProgressReportService(ProgressReportRepository(db), notifications)
    return service.generate_weekly_reports()


def run_progress_behind_alert_job(db: Session, email_sender: EmailSender) -> int:
    notifications = NotificationService(NotificationRepository(db), email_sender)
    service = ProgressReportService(ProgressReportRepository(db), notifications)
    return service.alert_behind_roadmaps()


def run_tuition_monthly_invoice_job(db: Session, email_sender: EmailSender) -> int:
    notifications = NotificationService(NotificationRepository(db), email_sender)
    service = TuitionBillingService(TuitionInvoiceRepository(db), notifications)
    return service.generate_monthly_invoices()


def run_tuition_overdue_reminder_job(db: Session, email_sender: EmailSender) -> int:
    notifications = NotificationService(NotificationRepository(db), email_sender)
    service = TuitionBillingService(TuitionInvoiceRepository(db), notifications)
    return service.mark_overdue_invoices()


def run_reputation_recalculation_job(db: Session, email_sender: EmailSender) -> int:
    del email_sender
    return ReputationService(ReputationRepository(db)).recalculate_nightly()


def build_default_jobs() -> tuple[PeriodicJob, ...]:
    """Danh sách tác vụ định kỳ theo D15."""
    return (
        PeriodicJob(
            name="request-expiry-reminder",
            interval_seconds=HOURLY_INTERVAL_SECONDS,
            handler=run_request_expiry_job,
        ),
        PeriodicJob(
            name="session-upcoming-reminder",
            interval_seconds=HOURLY_INTERVAL_SECONDS,
            handler=run_session_upcoming_reminder_job,
        ),
        PeriodicJob(
            name="session-auto-confirm",
            interval_seconds=HOURLY_INTERVAL_SECONDS,
            handler=run_session_auto_confirm_job,
        ),
        PeriodicJob(
            name="weekly-progress-report",
            interval_seconds=HOURLY_INTERVAL_SECONDS,
            handler=run_weekly_progress_report_job,
        ),
        PeriodicJob(
            name="progress-behind-alert",
            interval_seconds=HOURLY_INTERVAL_SECONDS,
            handler=run_progress_behind_alert_job,
        ),
        PeriodicJob(
            name="tuition-monthly-invoice",
            interval_seconds=HOURLY_INTERVAL_SECONDS,
            handler=run_tuition_monthly_invoice_job,
        ),
        PeriodicJob(
            name="tuition-overdue-reminder",
            interval_seconds=HOURLY_INTERVAL_SECONDS,
            handler=run_tuition_overdue_reminder_job,
        ),
        PeriodicJob(
            name="reputation-score-recalculation",
            interval_seconds=DAILY_INTERVAL_SECONDS,
            handler=run_reputation_recalculation_job,
        ),
    )
