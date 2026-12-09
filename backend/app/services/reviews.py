from uuid import UUID, uuid4

from app.core.clock import utc_now
from app.core.constants import NotificationType
from app.db.models import Review
from app.repositories.reviews import ReviewRepository
from app.schemas.reviews import CreateReviewRequest, ReviewResponse, RoadmapReviewsResponse
from app.services.audit_logs import AuditLogService
from app.services.errors import ConflictError, ForbiddenError, NotFoundError
from app.services.notifications import NotificationService, PendingEmail
from app.services.reputation import ReputationService
from app.services.reputation_flags import ReputationFlagService, to_review_response

ROADMAP_NOT_FOUND = "Không tìm thấy lộ trình."
REVIEW_NOT_FOUND = "Không tìm thấy đánh giá."
CANNOT_REVIEW_WITHOUT_SESSION = "Lộ trình chưa có buổi học hoàn thành nên chưa đánh giá được."
ALREADY_REVIEWED = "Bạn đã đánh giá lộ trình này."
CANNOT_REPLY_OWN_REVIEW = "Bạn không thể phản hồi đánh giá của chính mình."
ALREADY_REPLIED = "Đánh giá này đã được phản hồi."


def _roadmap_link(roadmap_id: UUID, *, is_tutor: bool) -> str:
    prefix = "/tutor/roadmaps" if is_tutor else "/parent/roadmaps"
    return f"{prefix}/{roadmap_id}"


class ReviewService:
    def __init__(
        self,
        reviews: ReviewRepository,
        reputation: ReputationService,
        flags: ReputationFlagService,
        audit: AuditLogService,
        notifications: NotificationService,
    ) -> None:
        self.reviews = reviews
        self.reputation = reputation
        self.flags = flags
        self.audit = audit
        self.notifications = notifications

    def get_roadmap_reviews(self, user_id: UUID, roadmap_id: UUID) -> RoadmapReviewsResponse:
        roadmap = self.reviews.get_roadmap_for_participant(roadmap_id, user_id)
        if roadmap is None:
            raise NotFoundError(ROADMAP_NOT_FOUND)

        rows = self.reviews.list_by_roadmap(roadmap_id)
        my_review: ReviewResponse | None = None
        received_review: ReviewResponse | None = None
        for row in rows:
            if row.reviewer_id == user_id:
                my_review = to_review_response(row)
            elif row.reviewee_id == user_id:
                received_review = to_review_response(row)

        eligible_status = roadmap.status in ("Active", "Ended")
        can_review = (
            eligible_status
            and my_review is None
            and self.reviews.has_completed_session(roadmap_id)
        )
        return RoadmapReviewsResponse(
            canReview=can_review,
            myReview=my_review,
            receivedReview=received_review,
        )

    def create_review(
        self,
        user_id: UUID,
        roadmap_id: UUID,
        body: CreateReviewRequest,
        *,
        reviewer_name: str,
    ) -> ReviewResponse:
        roadmap = self.reviews.get_roadmap_for_participant(roadmap_id, user_id, for_update=True)
        if roadmap is None:
            raise NotFoundError(ROADMAP_NOT_FOUND)

        if roadmap.status not in ("Active", "Ended") or not self.reviews.has_completed_session(
            roadmap_id
        ):
            raise ConflictError(CANNOT_REVIEW_WITHOUT_SESSION)

        if self.reviews.get_by_roadmap_and_reviewer(roadmap_id, user_id) is not None:
            raise ConflictError(ALREADY_REVIEWED)

        reviewee_is_tutor = user_id == roadmap.parent_id
        reviewee_id = roadmap.tutor_id if reviewee_is_tutor else roadmap.parent_id
        now = utc_now()

        review = Review(
            id=uuid4(),
            roadmap_id=roadmap.id,
            reviewer_id=user_id,
            reviewee_id=reviewee_id,
            stars=body.stars,
            comment=body.comment,
            created_at=now,
        )
        if not self.reviews.try_insert(review):
            raise ConflictError(ALREADY_REVIEWED)

        self.reputation.recalculate_for_user(reviewee_id, now=now)

        pending_emails: list[PendingEmail] = []
        if reviewee_is_tutor:
            pending_emails.extend(
                self.flags.check_low_rating_after_review(
                    reviewee_id, latest_stars=body.stars, now=now
                )
            )

        self.audit.record_transition(
            actor_id=user_id,
            entity="Review",
            entity_id=review.id,
            action="Create",
            from_status=None,
            to_status=f"{body.stars}Stars",
            created_at=now,
        )
        pending_emails.extend(
            self.notifications.queue_many(
                [reviewee_id],
                NotificationType.ROADMAP,
                "Bạn có đánh giá mới",
                f"{reviewer_name} đã gửi đánh giá {body.stars} sao cho lộ trình học.",
                link=_roadmap_link(roadmap.id, is_tutor=reviewee_is_tutor),
            )
        )
        self.reviews.commit()
        self.notifications.dispatch_emails(pending_emails)

        loaded = self.reviews.get_with_relations(review.id)
        assert loaded is not None
        return to_review_response(loaded)

    def reply_review(self, user_id: UUID, review_id: UUID, *, reply: str) -> ReviewResponse:
        review = self.reviews.get_with_relations(review_id)
        if review is None or user_id not in (review.reviewer_id, review.reviewee_id):
            raise NotFoundError(REVIEW_NOT_FOUND)
        if user_id == review.reviewer_id:
            raise ForbiddenError(CANNOT_REPLY_OWN_REVIEW)

        now = utc_now()
        updated = self.reviews.set_reply_if_unreplied(review_id, user_id, reply, now)
        if not updated:
            raise ConflictError(ALREADY_REPLIED)

        self.audit.record_transition(
            actor_id=user_id,
            entity="Review",
            entity_id=review_id,
            action="Reply",
            from_status="Unreplied",
            to_status="Replied",
            created_at=now,
        )
        reviewer_is_tutor = review.reviewer_id == review.roadmap.tutor_id
        pending_emails = self.notifications.queue_many(
            [review.reviewer_id],
            NotificationType.ROADMAP,
            "Đánh giá của bạn đã được phản hồi",
            f"{review.reviewee.full_name} đã phản hồi đánh giá của bạn.",
            link=_roadmap_link(review.roadmap_id, is_tutor=reviewer_is_tutor),
        )
        self.reviews.commit()
        self.notifications.dispatch_emails(pending_emails)

        refreshed = self.reviews.get_with_relations(review_id)
        assert refreshed is not None
        return to_review_response(refreshed)
