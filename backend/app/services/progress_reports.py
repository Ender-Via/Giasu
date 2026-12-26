from collections.abc import Sequence
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID, uuid4

from app.core.clock import VIETNAM_TIMEZONE, as_utc, utc_now
from app.core.constants import NotificationType
from app.db.models import LearningRoadmap, ProgressReport, RoadmapPlanItem
from app.repositories.progress_reports import ProgressReportRepository
from app.schemas.progress_reports import (
    ProgressReportCreateRequest,
    ProgressReportItemResponse,
    ProgressReportPageResponse,
    ProgressReportQuery,
    ScheduleStatusResponse,
)
from app.schemas.session_summary import SessionSummary
from app.services.errors import ConflictError, InvalidInputError, NotFoundError
from app.services.notifications import NotificationPayload, NotificationService

ROADMAP_NOT_FOUND = "Không tìm thấy lộ trình."
ACTIVE_ROADMAP_REQUIRED = "Chỉ tạo báo cáo tiến độ cho lộ trình đang học."
DEFAULT_WORKER_BATCH_SIZE = 100
BEHIND_DAYS_OFFSET = 14
WEEKLY_REPORT_RELEASE_HOUR = 20


def _to_float(value: Decimal) -> float:
    return float(Decimal(str(value)))


def _to_report_item(report: ProgressReport, summary: SessionSummary) -> ProgressReportItemResponse:
    return ProgressReportItemResponse(
        sessionSummary=summary,
        id=report.id,
        roadmapId=report.roadmap_id,
        periodStart=report.period_start,
        periodEnd=report.period_end,
        sessionsCompleted=report.sessions_completed,
        planCompletionPercent=_to_float(report.plan_completion_percent),
        averageScore=(
            _to_float(report.average_score) if report.average_score is not None else None
        ),
        isBehindSchedule=report.is_behind_schedule,
        tutorComment=report.tutor_comment,
        isAuto=report.is_auto,
        generatedAtUtc=as_utc(report.generated_at),
    )


def compute_schedule_status(
    roadmap: LearningRoadmap,
    plan_items: Sequence[RoadmapPlanItem],
    today_vn: date,
) -> ScheduleStatusResponse:
    if roadmap.status != "Active":
        return ScheduleStatusResponse(isBehindSchedule=False, overdueWeeks=[], lagWeeks=0)

    overdue_weeks: list[int] = []
    lag_weeks = 0
    for item in plan_items:
        if item.is_done:
            continue
        threshold_date = roadmap.start_date + timedelta(
            days=item.week_number * 7 + BEHIND_DAYS_OFFSET
        )
        if today_vn >= threshold_date:
            overdue_weeks.append(item.week_number)
            week_end = roadmap.start_date + timedelta(days=item.week_number * 7 - 1)
            lag_weeks = max(lag_weeks, (today_vn - week_end).days // 7)

    overdue_weeks.sort()
    return ScheduleStatusResponse(
        isBehindSchedule=bool(overdue_weeks),
        overdueWeeks=overdue_weeks,
        lagWeeks=lag_weeks,
    )


def latest_closed_weekly_period(now: datetime) -> tuple[date, date]:
    """Xác định tuần [Thứ Hai, Chủ nhật] gần nhất đã đóng (từ 20:00 Chủ nhật giờ VN)."""
    now_vn = now.astimezone(VIETNAM_TIMEZONE)
    today_vn = now_vn.date()
    if now_vn.weekday() == 6 and now_vn.time() >= time(WEEKLY_REPORT_RELEASE_HOUR, 0):
        period_end = today_vn
    else:
        period_end = today_vn - timedelta(days=now_vn.weekday() + 1)
    period_start = period_end - timedelta(days=6)
    return period_start, period_end


def _calculate_plan_completion(plan_items: Sequence[RoadmapPlanItem]) -> Decimal:
    total = len(plan_items)
    if total == 0:
        return Decimal("0.0")
    done_count = sum(1 for item in plan_items if item.is_done)
    return ((Decimal(done_count) * Decimal("100")) / Decimal(total)).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_UP
    )


def _calculate_average_score(scores: Sequence[Decimal]) -> Decimal | None:
    if not scores:
        return None
    total = sum((Decimal(str(score)) for score in scores), Decimal("0"))
    return (total / Decimal(len(scores))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _format_week_list(weeks: Sequence[int]) -> str:
    return ", ".join(str(week) for week in weeks)


class ProgressReportService:
    """Quản lý báo cáo tiến độ và cảnh báo lệch tiến độ (FR-22, FR-23, D35)."""

    def __init__(
        self,
        repository: ProgressReportRepository,
        notifications: NotificationService,
    ) -> None:
        self.repository = repository
        self.notifications = notifications

    def list_reports(
        self,
        user_id: UUID,
        roadmap_id: UUID,
        query: ProgressReportQuery,
    ) -> ProgressReportPageResponse:
        roadmap = self.repository.get_roadmap_for_participant(roadmap_id, user_id)
        if roadmap is None:
            raise NotFoundError(ROADMAP_NOT_FOUND)

        items, total_count = self.repository.list_reports(
            roadmap.id,
            page=query.page,
            page_size=query.pageSize,
        )
        plan_items = (
            self.repository.list_plan_items(roadmap.id) if roadmap.status == "Active" else ()
        )
        today_vn = utc_now().astimezone(VIETNAM_TIMEZONE).date()
        schedule_status = compute_schedule_status(roadmap, plan_items, today_vn)
        summaries = self.repository.session_summaries(roadmap.id, items)
        return ProgressReportPageResponse(
            items=[_to_report_item(item, summaries[item.id]) for item in items],
            page=query.page,
            pageSize=query.pageSize,
            totalCount=total_count,
            scheduleStatus=schedule_status,
        )

    def create_manual_report(
        self,
        tutor_id: UUID,
        roadmap_id: UUID,
        body: ProgressReportCreateRequest,
    ) -> ProgressReportItemResponse:
        roadmap = self.repository.get_roadmap_for_tutor(roadmap_id, tutor_id, for_update=True)
        if roadmap is None:
            raise NotFoundError(ROADMAP_NOT_FOUND)
        if roadmap.status != "Active":
            raise ConflictError(ACTIVE_ROADMAP_REQUIRED)

        now = utc_now()
        today_vn = now.astimezone(VIETNAM_TIMEZONE).date()
        self.validate_period_bounds(roadmap, body.periodStart, body.periodEnd, today_vn)

        report = self._build_report(
            roadmap,
            period_start=body.periodStart,
            period_end=body.periodEnd,
            tutor_comment=body.tutorComment,
            is_auto=False,
            now=now,
            today_vn=today_vn,
        )
        summary = self.repository.session_summaries(roadmap.id, [report])[report.id]
        self.repository.add_report(report)
        pending_emails = self.notifications.queue_personalized(
            NotificationType.PROGRESS,
            [
                NotificationPayload(
                    recipient_id=roadmap.parent_id,
                    title="Báo cáo tiến độ học tập mới",
                    message=(
                        f"Gia sư vừa gửi báo cáo tiến độ giai đoạn "
                        f"{body.periodStart.strftime('%d/%m/%Y')}–"
                        f"{body.periodEnd.strftime('%d/%m/%Y')}."
                    ),
                    link=f"/parent/roadmaps/{roadmap.id}?tab=progress",
                )
            ],
        )
        self.repository.commit()
        self.notifications.dispatch_emails(pending_emails)
        return _to_report_item(report, summary)

    def generate_weekly_reports(self, *, batch_size: int = DEFAULT_WORKER_BATCH_SIZE) -> int:
        if batch_size < 1:
            raise ValueError("batch_size phải lớn hơn 0.")

        # Chốt mốc thời gian và kỳ tuần một lần cho toàn bộ lượt chạy để các batch đồng nhất.
        now = utc_now()
        today_vn = now.astimezone(VIETNAM_TIMEZONE).date()
        period_start, period_end = latest_closed_weekly_period(now)
        created_count = 0
        while True:
            roadmaps = self.repository.lock_roadmaps_due_weekly_report(
                period_start=period_start,
                period_end=period_end,
                limit=batch_size,
            )
            if not roadmaps:
                break

            roadmap_ids = [roadmap.id for roadmap in roadmaps]
            plan_items_by_roadmap = self.repository.list_plan_items_by_roadmaps(roadmap_ids)
            session_counts = self.repository.count_completed_sessions_by_roadmaps(
                roadmap_ids,
                period_start=period_start,
                period_end=period_end,
            )
            scores_by_roadmap = self.repository.list_assessment_scores_by_roadmaps(
                roadmap_ids,
                period_start=period_start,
                period_end=period_end,
            )

            payloads: list[NotificationPayload] = []
            batch_created = 0
            for roadmap in roadmaps:
                report = self._build_report(
                    roadmap,
                    period_start=period_start,
                    period_end=period_end,
                    tutor_comment=None,
                    is_auto=True,
                    now=now,
                    today_vn=today_vn,
                    plan_items=plan_items_by_roadmap.get(roadmap.id, ()),
                    sessions_completed=session_counts.get(roadmap.id, 0),
                    scores=scores_by_roadmap.get(roadmap.id, ()),
                )
                if not self.repository.try_insert_auto_report(report):
                    continue
                batch_created += 1
                payloads.append(
                    NotificationPayload(
                        recipient_id=roadmap.parent_id,
                        title="Báo cáo tiến độ tuần mới",
                        message=(
                            f"Hệ thống đã tổng hợp báo cáo tiến độ tuần "
                            f"{period_start.strftime('%d/%m/%Y')}–"
                            f"{period_end.strftime('%d/%m/%Y')}."
                        ),
                        link=f"/parent/roadmaps/{roadmap.id}?tab=progress",
                    )
                )

            pending_emails = self.notifications.queue_personalized(
                NotificationType.PROGRESS,
                payloads,
            )
            self.repository.commit()
            self.notifications.dispatch_emails(pending_emails)
            created_count += batch_created

            if len(roadmaps) < batch_size or batch_created == 0:
                break

        return created_count

    def alert_behind_roadmaps(self, *, batch_size: int = DEFAULT_WORKER_BATCH_SIZE) -> int:
        if batch_size < 1:
            raise ValueError("batch_size phải lớn hơn 0.")

        now = utc_now()
        today_vn = now.astimezone(VIETNAM_TIMEZONE).date()
        alerted_roadmaps = 0
        while True:
            locked_roadmaps = self.repository.lock_roadmaps_due_behind_alert(
                today_vn=today_vn,
                limit=batch_size,
            )
            if not locked_roadmaps:
                break

            payloads: list[NotificationPayload] = []
            batch_alerted = 0
            for roadmap in locked_roadmaps:
                alerted_weeks = self.repository.mark_overdue_plan_items_behind_alerted(
                    roadmap,
                    today_vn=today_vn,
                    now=now,
                )
                if not alerted_weeks:
                    continue
                batch_alerted += 1
                weeks_text = _format_week_list(alerted_weeks)
                message = (
                    f"Lộ trình học đang chậm từ 2 tuần trở lên ở các tuần: {weeks_text}. "
                    "Vui lòng rà soát lại tiến độ học tập."
                )
                payloads.append(
                    NotificationPayload(
                        recipient_id=roadmap.tutor_id,
                        title="Cảnh báo lệch tiến độ học tập",
                        message=message,
                        link=f"/tutor/roadmaps/{roadmap.id}?tab=progress",
                    )
                )
                payloads.append(
                    NotificationPayload(
                        recipient_id=roadmap.parent_id,
                        title="Cảnh báo lệch tiến độ học tập",
                        message=message,
                        link=f"/parent/roadmaps/{roadmap.id}?tab=progress",
                    )
                )

            pending_emails = self.notifications.queue_personalized(
                NotificationType.PROGRESS,
                payloads,
            )
            self.repository.commit()
            self.notifications.dispatch_emails(pending_emails)
            alerted_roadmaps += batch_alerted

            if len(locked_roadmaps) < batch_size or batch_alerted == 0:
                break

        return alerted_roadmaps

    @staticmethod
    def validate_period_bounds(
        roadmap: LearningRoadmap,
        period_start: date,
        period_end: date,
        today_vn: date,
    ) -> None:
        errors: list[str] = []
        if period_start < roadmap.start_date:
            errors.append(
                "Ngày bắt đầu (periodStart) không được trước ngày bắt đầu lộ trình."
            )
        if period_end > today_vn:
            errors.append(
                "Ngày kết thúc (periodEnd) không được ở tương lai theo giờ Việt Nam."
            )
        if errors:
            raise InvalidInputError(errors=errors)

    def _build_report(
        self,
        roadmap: LearningRoadmap,
        *,
        period_start: date,
        period_end: date,
        tutor_comment: str | None,
        is_auto: bool,
        now: datetime,
        today_vn: date,
        plan_items: Sequence[RoadmapPlanItem] | None = None,
        sessions_completed: int | None = None,
        scores: Sequence[Decimal] | None = None,
    ) -> ProgressReport:
        resolved_plan_items = (
            self.repository.list_plan_items(roadmap.id) if plan_items is None else plan_items
        )
        resolved_sessions = (
            self.repository.count_completed_sessions(
                roadmap.id,
                period_start=period_start,
                period_end=period_end,
            )
            if sessions_completed is None
            else sessions_completed
        )
        resolved_scores = (
            self.repository.list_assessment_scores(
                roadmap.id,
                period_start=period_start,
                period_end=period_end,
            )
            if scores is None
            else scores
        )
        schedule_status = compute_schedule_status(roadmap, resolved_plan_items, today_vn)
        return ProgressReport(
            id=uuid4(),
            roadmap_id=roadmap.id,
            period_start=period_start,
            period_end=period_end,
            sessions_completed=resolved_sessions,
            plan_completion_percent=_calculate_plan_completion(resolved_plan_items),
            average_score=_calculate_average_score(resolved_scores),
            is_behind_schedule=schedule_status.isBehindSchedule,
            tutor_comment=tutor_comment,
            is_auto=is_auto,
            generated_at=now,
        )
