from app.core.clock import utc_now
from app.core.constants import NotificationType
from app.db.models import TutorRequest
from app.repositories.request_expiry import RequestExpiryRepository
from app.services.notifications import NotificationPayload, NotificationService

DEFAULT_REMINDER_BATCH_SIZE = 100
REMINDER_LINK = "/parent/jobs?status=Recruiting"


def _build_reminder_message(request: TutorRequest) -> tuple[str, str]:
    subject_name = request.subject.name if request.subject is not None else ""
    label = request.title or (f"môn {subject_name}" if subject_name else "tìm gia sư")
    title = "Tin tìm gia sư đã đủ 30 ngày"
    message = (
        f"Tin {label} đã đăng đủ 30 ngày nhưng chưa tuyển được gia sư. "
        "Bạn có thể gia hạn thêm 30 ngày hoặc điều chỉnh tiêu chí."
    )
    return title, message


class RequestExpiryService:
    """Xử lý nhắc gia hạn tin tìm gia sư quá 30 ngày (FR-35, D15)."""

    def __init__(
        self,
        repository: RequestExpiryRepository,
        notifications: NotificationService,
    ) -> None:
        self.repository = repository
        self.notifications = notifications

    def remind_expired_requests(self, *, batch_size: int = DEFAULT_REMINDER_BATCH_SIZE) -> int:
        if batch_size < 1:
            raise ValueError("batch_size phải lớn hơn 0.")

        reminded_count = 0
        while True:
            now = utc_now()
            due_requests = self.repository.lock_due_requests(now=now, limit=batch_size)
            if not due_requests:
                break

            reminded_ids = self.repository.mark_many_reminded(
                [request.id for request in due_requests], now=now
            )
            if not reminded_ids:
                self.repository.rollback()
                break

            payloads: list[NotificationPayload] = []
            for request in due_requests:
                if request.id not in reminded_ids:
                    continue
                title, message = _build_reminder_message(request)
                payloads.append(
                    NotificationPayload(
                        recipient_id=request.parent_id,
                        title=title,
                        message=message,
                        link=REMINDER_LINK,
                    )
                )

            pending_emails = self.notifications.queue_personalized(
                NotificationType.REQUEST_EXPIRY,
                payloads,
            )
            self.repository.commit()
            self.notifications.dispatch_emails(pending_emails)
            reminded_count += len(reminded_ids)

            if len(due_requests) < batch_size:
                break

        return reminded_count
