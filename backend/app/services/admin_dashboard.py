import re
from datetime import date, datetime, time, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from app.core.clock import VIETNAM_TIMEZONE, as_utc, utc_now
from app.repositories.admin_dashboard import AdminDashboardRepository
from app.schemas.admin_dashboard import (
    AdminDashboardAssessmentsResponse,
    AdminDashboardFunnelResponse,
    AdminDashboardQueueResponse,
    AdminDashboardRequestsResponse,
    AdminDashboardResponse,
    AdminDashboardRoadmapsResponse,
    AdminDashboardSanctionsResponse,
    AdminDashboardTuitionResponse,
    AdminDashboardViolationsResponse,
)
from app.services.errors import InvalidInputError

DEFAULT_RANGE_DAYS = 30
MAX_RANGE_DAYS = 366
YYYY_MM_DD_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

MSG_BOTH_DATES_REQUIRED = "Cần chọn cả ngày bắt đầu và ngày kết thúc."
MSG_INVALID_FROM_DATE = "Ngày bắt đầu không đúng định dạng yyyy-MM-dd."
MSG_INVALID_TO_DATE = "Ngày kết thúc không đúng định dạng yyyy-MM-dd."
MSG_START_AFTER_END = "Ngày bắt đầu không được sau ngày kết thúc."
MSG_END_AFTER_TODAY = "Ngày kết thúc không được sau hôm nay."
MSG_MAX_RANGE_EXCEEDED = "Khoảng thời gian tối đa 366 ngày."


def _normalize_raw(raw: str | None) -> str | None:
    if raw is None:
        return None
    cleaned = raw.strip()
    return cleaned or None


def _parse_date(raw: str, error_message: str) -> date:
    if not YYYY_MM_DD_RE.match(raw):
        raise InvalidInputError(error_message)
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise InvalidInputError(error_message) from exc


def _resolve_date_range(
    from_date_raw: str | None, to_date_raw: str | None, today_vn: date
) -> tuple[date, date]:
    normalized_from = _normalize_raw(from_date_raw)
    normalized_to = _normalize_raw(to_date_raw)

    if normalized_from is None and normalized_to is None:
        return today_vn - timedelta(days=DEFAULT_RANGE_DAYS - 1), today_vn

    parsed_from = (
        _parse_date(normalized_from, MSG_INVALID_FROM_DATE)
        if normalized_from is not None
        else None
    )
    parsed_to = (
        _parse_date(normalized_to, MSG_INVALID_TO_DATE)
        if normalized_to is not None
        else None
    )

    if parsed_from is None or parsed_to is None:
        raise InvalidInputError(MSG_BOTH_DATES_REQUIRED)
    if parsed_from > parsed_to:
        raise InvalidInputError(MSG_START_AFTER_END)
    if parsed_to > today_vn:
        raise InvalidInputError(MSG_END_AFTER_TODAY)
    if (parsed_to - parsed_from).days + 1 > MAX_RANGE_DAYS:
        raise InvalidInputError(MSG_MAX_RANGE_EXCEEDED)

    return parsed_from, parsed_to


class AdminDashboardService:
    """Dịch vụ tổng hợp thống kê quản trị theo khoảng ngày (FR-33, UC-19)."""

    def __init__(self, repository: AdminDashboardRepository) -> None:
        self.repository = repository

    def get_dashboard(
        self,
        *,
        from_date_raw: str | None = None,
        to_date_raw: str | None = None,
    ) -> AdminDashboardResponse:
        now = utc_now()
        today_vn = now.astimezone(VIETNAM_TIMEZONE).date()
        from_date, to_date = _resolve_date_range(from_date_raw, to_date_raw, today_vn)

        try:
            start_utc = datetime.combine(from_date, time.min, tzinfo=VIETNAM_TIMEZONE).astimezone(
                timezone.utc
            )
        except OverflowError as exc:
            raise InvalidInputError(MSG_INVALID_FROM_DATE) from exc
        try:
            end_exclusive_utc = datetime.combine(
                to_date + timedelta(days=1), time.min, tzinfo=VIETNAM_TIMEZONE
            ).astimezone(timezone.utc)
        except OverflowError as exc:
            raise InvalidInputError(MSG_INVALID_TO_DATE) from exc
        from_month = from_date.replace(day=1)
        to_month = to_date.replace(day=1)

        queue = self.repository.get_queue_counts()
        requests = self.repository.get_request_stats(start_utc, end_exclusive_utc)
        funnel = self.repository.get_funnel_stats(start_utc, end_exclusive_utc)
        roadmaps = self.repository.get_roadmap_stats(start_utc, end_exclusive_utc, today_vn)
        assessments = self.repository.get_assessment_stats(from_date, to_date)
        tuition = self.repository.get_tuition_stats(from_month, to_month)
        violations = self.repository.get_violation_stats(start_utc, end_exclusive_utc)

        if assessments.count == 0 or assessments.score_sum is None:
            average_score = None
        else:
            total = Decimal(str(assessments.score_sum)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            average_score = float(
                (total / Decimal(assessments.count)).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
            )

        on_track = max(roadmaps.active_now - roadmaps.behind, 0)

        return AdminDashboardResponse(
            sessions=self.repository.get_session_stats(start_utc, end_exclusive_utc),
            fromDate=from_date,
            toDate=to_date,
            generatedAtUtc=as_utc(now),
            queue=AdminDashboardQueueResponse(
                pendingProfiles=queue.pending_profiles,
                pendingRequests=queue.pending_requests,
                pendingVerifications=queue.pending_verifications,
                openViolationReports=queue.open_violation_reports,
                openReputationFlags=queue.open_reputation_flags,
            ),
            requests=AdminDashboardRequestsResponse(
                created=requests.created,
                approved=requests.approved,
                hired=requests.hired,
                closed=requests.closed,
                recruitingNow=requests.recruiting_now,
            ),
            funnel=AdminDashboardFunnelResponse(
                applications=funnel.applications,
                viewed=funnel.viewed,
                trialInvited=funnel.trial_invited,
                hired=funnel.hired,
            ),
            roadmaps=AdminDashboardRoadmapsResponse(
                activeNow=roadmaps.active_now,
                onTrack=on_track,
                behind=roadmaps.behind,
                startedInRange=roadmaps.started_in_range,
                endedInRange=roadmaps.ended_in_range,
            ),
            assessments=AdminDashboardAssessmentsResponse(
                count=assessments.count,
                averageScore=average_score,
            ),
            tuition=AdminDashboardTuitionResponse(
                invoiceCount=tuition.invoice_count,
                invoicedAmount=tuition.invoiced_amount,
                paidAmount=tuition.paid_amount,
                overdueCount=tuition.overdue_count,
                overdueAmount=tuition.overdue_amount,
            ),
            violations=AdminDashboardViolationsResponse(
                reportsCreated=violations.reports_created,
                resolved=violations.resolved,
                dismissed=violations.dismissed,
                sanctions=AdminDashboardSanctionsResponse(
                    Warning=violations.warning,
                    FeatureLock=violations.feature_lock,
                    PermanentBan=violations.permanent_ban,
                ),
            ),
        )
