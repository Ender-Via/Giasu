from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.email_sender import EmailSender
from app.repositories.notifications import NotificationRepository
from app.repositories.progress_reports import ProgressReportRepository
from app.repositories.request_expiry import RequestExpiryRepository
from app.repositories.session_jobs import SessionJobRepository
from app.services.notifications import NotificationService
from app.services.progress_reports import ProgressReportService
from app.services.request_expiry import RequestExpiryService
from app.services.session_jobs import SessionJobService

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


def build_default_jobs() -> tuple[PeriodicJob, ...]:
    """Danh sách tác vụ định kỳ theo D15; tuition-overdue-reminder bổ sung sau S08-03."""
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
    )
