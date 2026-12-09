from datetime import datetime
from typing import cast
from uuid import UUID, uuid4

from app.core.clock import as_utc, as_utc_or_none, utc_now
from app.core.constants import NotificationType, ReputationFlagKind, ReputationFlagStatus
from app.db.models import ReputationFlag, Review
from app.repositories.reputation_flags import ReputationFlagRepository
from app.schemas.reviews import (
    ReputationFlagItem,
    ReputationFlagKindName,
    ReputationFlagPage,
    ReputationFlagQuery,
    ReputationFlagReviewPage,
    ReputationFlagTutorSummary,
    ReviewResponse,
)
from app.services.audit_logs import AuditLogService
from app.services.errors import ConflictError, NotFoundError
from app.services.notifications import NotificationService, PendingEmail

FLAG_NOT_FOUND = "Không tìm thấy cờ cảnh báo."
FLAG_ALREADY_HANDLED = "Cờ cảnh báo này đã được xử lý."
MIN_REVIEWS_FOR_LOW_RATING_FLAG = 5
LOW_RATING_LINK = "/admin/violations?view=flags"


def to_review_response(review: Review) -> ReviewResponse:
    return ReviewResponse(
        id=review.id,
        stars=review.stars,
        comment=review.comment,
        reply=review.reply,
        repliedAtUtc=as_utc_or_none(review.replied_at),
        createdAtUtc=as_utc(review.created_at),
        reviewerName=review.reviewer.full_name,
    )


def _format_low_rating_reason(one_star_count: int, total_reviews: int) -> str:
    percent = f"{(one_star_count * 100) / total_reviews:.1f}".replace(".", ",")
    return f"{one_star_count}/{total_reviews} đánh giá 1 sao ({percent}%)"


def _to_flag_item(
    flag: ReputationFlag, rating_counts: dict[UUID, tuple[int, int]]
) -> ReputationFlagItem:
    review_count, one_star_count = rating_counts.get(flag.tutor_id, (0, 0))
    return ReputationFlagItem(
        id=flag.id,
        kind=cast(ReputationFlagKindName, flag.kind),
        reason=flag.reason,
        tutor=ReputationFlagTutorSummary(
            userId=flag.tutor_id,
            fullName=flag.tutor.user.full_name,
            reputationScore=(
                float(flag.tutor.reputation_score)
                if flag.tutor.reputation_score is not None
                else None
            ),
            reviewCount=review_count,
            oneStarCount=one_star_count,
        ),
        reportId=flag.report_id,
        createdAtUtc=as_utc(flag.created_at),
        handledAtUtc=as_utc_or_none(flag.handled_at),
        handledByName=flag.handler.full_name if flag.handler is not None else None,
        handlingNote=flag.handling_note,
    )


class ReputationFlagService:
    def __init__(
        self,
        flags: ReputationFlagRepository,
        audit: AuditLogService,
        notifications: NotificationService,
    ) -> None:
        self.flags = flags
        self.audit = audit
        self.notifications = notifications

    def check_low_rating_after_review(
        self, tutor_id: UUID, *, latest_stars: int, now: datetime
    ) -> list[PendingEmail]:
        total_reviews, one_star_count = self.flags.get_tutor_rating_counts(tutor_id)
        if total_reviews < MIN_REVIEWS_FOR_LOW_RATING_FLAG:
            return []
        if one_star_count * 10 <= total_reviews * 3:
            return []
        if self.flags.has_open_low_rating_flag(tutor_id):
            return []
        if self.flags.has_handled_low_rating_flag(tutor_id) and latest_stars != 1:
            return []

        flag = ReputationFlag(
            id=uuid4(),
            tutor_id=tutor_id,
            kind=ReputationFlagKind.LOW_RATING,
            reason=_format_low_rating_reason(one_star_count, total_reviews),
            report_id=None,
            created_at=now,
        )
        if not self.flags.try_insert(flag):
            return []

        return self.notifications.queue_for_active_admins(
            NotificationType.VIOLATION,
            "Có cờ cảnh báo uy tín mới",
            f"Một gia sư vừa bị gắn cờ cảnh báo ({flag.reason}).",
            link=LOW_RATING_LINK,
        )

    def create_fraud_flag_for_report(
        self, tutor_id: UUID, *, report_id: UUID, now: datetime
    ) -> list[PendingEmail]:
        flag = ReputationFlag(
            id=uuid4(),
            tutor_id=tutor_id,
            kind=ReputationFlagKind.FRAUD_REPORT,
            reason="Bị báo cáo vi phạm loại lừa đảo.",
            report_id=report_id,
            created_at=now,
        )
        if not self.flags.try_insert(flag):
            return []

        return self.notifications.queue_for_active_admins(
            NotificationType.VIOLATION,
            "Có cờ cảnh báo lừa đảo mới",
            "Một gia sư vừa bị báo cáo vi phạm loại lừa đảo và được gắn cờ kiểm tra.",
            link=LOW_RATING_LINK,
        )

    def list_flags(self, query: ReputationFlagQuery) -> ReputationFlagPage:
        handled = query.status == ReputationFlagStatus.HANDLED
        rows, total = self.flags.list_flags(
            handled=handled, page=query.page, page_size=query.pageSize
        )
        rating_counts = self.flags.get_bulk_tutor_rating_counts({row.tutor_id for row in rows})
        return ReputationFlagPage(
            items=[_to_flag_item(row, rating_counts) for row in rows],
            page=query.page,
            pageSize=query.pageSize,
            totalCount=total,
        )

    def list_tutor_reviews(
        self, flag_id: UUID, *, page: int, page_size: int
    ) -> ReputationFlagReviewPage:
        flag = self.flags.get_by_id(flag_id)
        if flag is None:
            raise NotFoundError(FLAG_NOT_FOUND)
        rows, total = self.flags.list_reviews_for_tutor(
            flag.tutor_id, page=page, page_size=page_size
        )
        return ReputationFlagReviewPage(
            items=[to_review_response(row) for row in rows],
            page=page,
            pageSize=page_size,
            totalCount=total,
        )

    def handle_flag(self, admin_id: UUID, flag_id: UUID, *, note: str) -> ReputationFlagItem:
        now = utc_now()
        updated = self.flags.mark_handled_if_open(
            flag_id, admin_id=admin_id, note=note, handled_at=now
        )
        if not updated:
            existing = self.flags.get_by_id(flag_id)
            if existing is None:
                raise NotFoundError(FLAG_NOT_FOUND)
            raise ConflictError(FLAG_ALREADY_HANDLED)

        self.audit.record_transition(
            actor_id=admin_id,
            entity="ReputationFlag",
            entity_id=flag_id,
            action="Handle",
            from_status=ReputationFlagStatus.OPEN,
            to_status=ReputationFlagStatus.HANDLED,
            created_at=now,
        )
        self.flags.commit()

        refreshed = self.flags.get_by_id(flag_id)
        assert refreshed is not None
        rating_counts = self.flags.get_bulk_tutor_rating_counts({refreshed.tutor_id})
        return _to_flag_item(refreshed, rating_counts)
