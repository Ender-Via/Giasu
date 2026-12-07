from datetime import timedelta

from app.core.clock import VIETNAM_TIMEZONE, as_utc, utc_now
from app.core.constants import NotificationType
from app.repositories.session_jobs import SessionJobRepository
from app.services.notifications import NotificationPayload, NotificationService

DEFAULT_SESSION_JOB_BATCH_SIZE = 100
UPCOMING_REMINDER_WINDOW = timedelta(hours=24)
AUTO_CONFIRM_DELAY = timedelta(hours=48)


class SessionJobService:
    """Xử lý tác vụ định kỳ cho buổi học: nhắc lịch 24h và tự xác nhận 48h (D15, D27)."""

    def __init__(
        self,
        repository: SessionJobRepository,
        notifications: NotificationService,
    ) -> None:
        self.repository = repository
        self.notifications = notifications

    def remind_upcoming_sessions(
        self, *, batch_size: int = DEFAULT_SESSION_JOB_BATCH_SIZE
    ) -> int:
        if batch_size < 1:
            raise ValueError("batch_size phải lớn hơn 0.")

        reminded_count = 0
        while True:
            now = utc_now()
            horizon = now + UPCOMING_REMINDER_WINDOW
            due_rows = self.repository.lock_due_upcoming_sessions(
                now=now,
                horizon=horizon,
                limit=batch_size,
            )
            if not due_rows:
                break

            reminded_ids = self.repository.mark_many_reminded(
                [session.id for session, _ in due_rows],
                now=now,
                horizon=horizon,
            )
            if not reminded_ids:
                self.repository.rollback()
                break

            payloads: list[NotificationPayload] = []
            for session, roadmap in due_rows:
                if session.id not in reminded_ids:
                    continue
                start_vn = as_utc(session.scheduled_start_at).astimezone(VIETNAM_TIMEZONE)
                message = (
                    f"Bạn có buổi học sắp diễn ra lúc {start_vn.strftime('%H:%M ngày %d/%m/%Y')}."
                )
                payloads.append(
                    NotificationPayload(
                        recipient_id=roadmap.tutor_id,
                        title="Nhắc lịch học sắp tới",
                        message=message,
                        link=f"/tutor/roadmaps/{roadmap.id}?tab=sessions",
                    )
                )
                payloads.append(
                    NotificationPayload(
                        recipient_id=roadmap.parent_id,
                        title="Nhắc lịch học sắp tới",
                        message=message,
                        link=f"/parent/roadmaps/{roadmap.id}?tab=sessions",
                    )
                )

            pending_emails = self.notifications.queue_personalized(
                NotificationType.SESSION,
                payloads,
            )
            self.repository.commit()
            self.notifications.dispatch_emails(pending_emails)
            reminded_count += len(reminded_ids)

            if len(due_rows) < batch_size:
                break

        return reminded_count

    def auto_confirm_sessions(
        self, *, batch_size: int = DEFAULT_SESSION_JOB_BATCH_SIZE
    ) -> int:
        if batch_size < 1:
            raise ValueError("batch_size phải lớn hơn 0.")

        confirmed_count = 0
        while True:
            now = utc_now()
            cutoff = now - AUTO_CONFIRM_DELAY
            due_rows = self.repository.lock_due_auto_confirm_sessions(
                cutoff=cutoff,
                limit=batch_size,
            )
            if not due_rows:
                break

            confirmed_ids = self.repository.confirm_many(
                [session.id for session, _ in due_rows],
                cutoff=cutoff,
                now=now,
            )
            if not confirmed_ids:
                self.repository.rollback()
                break

            payloads: list[NotificationPayload] = []
            for session, roadmap in due_rows:
                if session.id not in confirmed_ids:
                    continue
                start_vn = as_utc(session.scheduled_start_at).astimezone(VIETNAM_TIMEZONE)
                message = (
                    f"Buổi học lúc {start_vn.strftime('%H:%M ngày %d/%m/%Y')} "
                    "đã được hệ thống tự động xác nhận hoàn thành sau 48 giờ."
                )
                payloads.append(
                    NotificationPayload(
                        recipient_id=roadmap.tutor_id,
                        title="Buổi học đã tự động xác nhận",
                        message=message,
                        link=f"/tutor/roadmaps/{roadmap.id}?tab=sessions",
                    )
                )
                payloads.append(
                    NotificationPayload(
                        recipient_id=roadmap.parent_id,
                        title="Buổi học đã tự động xác nhận",
                        message=message,
                        link=f"/parent/roadmaps/{roadmap.id}?tab=sessions",
                    )
                )

            pending_emails = self.notifications.queue_personalized(
                NotificationType.SESSION,
                payloads,
            )
            self.repository.commit()
            self.notifications.dispatch_emails(pending_emails)
            confirmed_count += len(confirmed_ids)

            if len(due_rows) < batch_size:
                break

        return confirmed_count
