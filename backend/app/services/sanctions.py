from datetime import datetime
from uuid import UUID

from app.core.clock import as_utc, utc_now
from app.repositories.violation_reports import ViolationReportRepository
from app.services.errors import ForbiddenError


def ensure_feature_not_locked(
    reports: ViolationReportRepository | None,
    user_id: UUID,
    *,
    now: datetime | None = None,
) -> None:
    """Chặn thao tác khi tài khoản đang bị khóa tính năng (BR-10, D23)."""
    if reports is None:
        return
    sanction = reports.get_active_feature_lock(user_id, now or utc_now())
    if sanction is not None and sanction.locked_until is not None:
        locked_date = as_utc(sanction.locked_until).strftime("%d/%m/%Y")
        raise ForbiddenError(f"Tài khoản bị khóa tính năng đến {locked_date}.")
