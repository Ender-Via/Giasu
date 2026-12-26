from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from app.core.clock import VIETNAM_TIMEZONE, as_utc_or_none, utc_now
from app.core.constants import ROLE_TUTOR
from app.db.models import Parent, Tutor
from app.repositories.reputation import ReputationRepository
from app.schemas.reviews import MyReputationResponse, ReputationSummary
from app.services.errors import NotFoundError

REPUTATION_JOB_NAME = "reputation-score-recalculation"
NIGHTLY_RUN_HOUR_VN = 2

_SCORE_QUANTIZER = Decimal("0.01")
_FIVE = Decimal("5")
_FIFTY = Decimal("50")
_THIRTY = Decimal("30")
_TWENTY = Decimal("20")


def compute_reputation_score(
    *,
    average_stars: Decimal | None,
    review_count: int,
    completed_sessions: int,
    cancelled_sessions: int,
    resolved_violations: int,
) -> Decimal | None:
    # Chưa có đánh giá thì chưa có điểm, không gán điểm mặc định.
    if review_count <= 0 or average_stars is None:
        return None
    s_part = average_stars / _FIVE
    total_decided = completed_sessions + cancelled_sessions
    c_part = (
        Decimal(completed_sessions) / Decimal(total_decided)
        if total_decided > 0
        else Decimal("1")
    )
    capped_violations = min(max(resolved_violations, 0), 5)
    v_part = Decimal("1") - (Decimal(capped_violations) / _FIVE)
    score = _FIFTY * s_part + _THIRTY * c_part + _TWENTY * v_part
    return score.quantize(_SCORE_QUANTIZER, rounding=ROUND_HALF_UP)


def _round_stars(avg_stars: Decimal | None, review_count: int) -> float | None:
    if review_count <= 0 or avg_stars is None:
        return None
    return float(avg_stars.quantize(_SCORE_QUANTIZER, rounding=ROUND_HALF_UP))


def visible_score(score: Decimal | None, review_count: int) -> float | None:
    """Ẩn điểm mặc định còn lưu từ trước của tài khoản chưa có đánh giá."""
    return float(score) if score is not None and review_count > 0 else None


class ReputationService:
    def __init__(self, repo: ReputationRepository) -> None:
        self.repo = repo

    def get_summary(self, user_id: UUID) -> ReputationSummary:
        profile = self.repo.get_role_profile(user_id)
        review_count, avg_stars = self.repo.get_review_stats(user_id)
        return ReputationSummary(
            score=(
                visible_score(profile.reputation_score, review_count)
                if profile is not None
                else None
            ),
            averageStars=_round_stars(avg_stars, review_count),
            reviewCount=review_count,
        )

    def get_my_reputation(self, user_id: UUID, role: str) -> MyReputationResponse:
        profile: Tutor | Parent | None = (
            self.repo.get_tutor(user_id)
            if role == ROLE_TUTOR
            else self.repo.get_parent(user_id)
        )
        if profile is None:
            raise NotFoundError("Không tìm thấy hồ sơ người dùng.")

        review_count, avg_stars = self.repo.get_review_stats(user_id)
        completed_sessions, cancelled_sessions = self.repo.get_session_counts(user_id)
        resolved_violations = self.repo.count_resolved_violations(user_id)

        return MyReputationResponse(
            score=visible_score(profile.reputation_score, review_count),
            averageStars=_round_stars(avg_stars, review_count),
            reviewCount=review_count,
            completedSessions=completed_sessions,
            cancelledSessions=cancelled_sessions,
            resolvedViolations=resolved_violations,
            calculatedAtUtc=as_utc_or_none(profile.reputation_calculated_at),
        )

    def recalculate_for_user(self, user_id: UUID, *, now: datetime | None = None) -> Decimal | None:
        profile = self.repo.get_role_profile(user_id, for_update=True)
        if profile is None:
            return None

        calculated_at = now or utc_now()
        review_count, avg_stars = self.repo.get_review_stats(user_id)
        completed_sessions, cancelled_sessions = self.repo.get_session_counts(user_id)
        resolved_violations = self.repo.count_resolved_violations(user_id)

        new_score = compute_reputation_score(
            average_stars=avg_stars,
            review_count=review_count,
            completed_sessions=completed_sessions,
            cancelled_sessions=cancelled_sessions,
            resolved_violations=resolved_violations,
        )
        profile.reputation_score = new_score
        profile.reputation_calculated_at = calculated_at
        return new_score

    def recalculate_nightly(self) -> int:
        now = utc_now()
        now_vn = now.astimezone(VIETNAM_TIMEZONE)
        if now_vn.hour < NIGHTLY_RUN_HOUR_VN:
            return 0

        today_vn = now_vn.date()
        state = self.repo.lock_or_create_job_state(
            REPUTATION_JOB_NAME,
            initial_date=today_vn - timedelta(days=1),
            initial_at=now - timedelta(days=1),
        )
        if state.last_run_date >= today_vn:
            self.repo.rollback()
            return 0

        tutors, parents = self.repo.list_nightly_targets()
        all_profiles: list[Tutor | Parent] = [*tutors, *parents]
        user_ids = {profile.user_id for profile in all_profiles}

        review_stats = self.repo.get_bulk_review_stats(user_ids)
        session_counts = self.repo.get_bulk_session_counts(user_ids)
        violation_counts = self.repo.get_bulk_resolved_violations(user_ids)

        updated = 0
        for profile in all_profiles:
            review_count, avg_stars = review_stats.get(profile.user_id, (0, None))
            completed_sessions, cancelled_sessions = session_counts.get(profile.user_id, (0, 0))
            resolved_violations = violation_counts.get(profile.user_id, 0)
            new_score = compute_reputation_score(
                average_stars=avg_stars,
                review_count=review_count,
                completed_sessions=completed_sessions,
                cancelled_sessions=cancelled_sessions,
                resolved_violations=resolved_violations,
            )
            if profile.reputation_score != new_score or profile.reputation_calculated_at is None:
                updated += 1
            profile.reputation_score = new_score
            profile.reputation_calculated_at = now

        state.last_run_date = today_vn
        state.last_run_at = now
        self.repo.commit()
        return updated
