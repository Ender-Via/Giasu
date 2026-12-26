from collections import defaultdict
from collections.abc import Sequence
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import and_, exists, func, literal, or_, select, union_all, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.clock import VIETNAM_TIMEZONE
from app.db.models import Assessment, ClassSession, LearningRoadmap, ProgressReport, RoadmapPlanItem
from app.repositories.session_summary import summary_columns, to_summary
from app.repositories.sql_expressions import AddDays
from app.schemas.session_summary import SessionSummary


class ProgressReportRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_roadmap_for_participant(
        self, roadmap_id: UUID, user_id: UUID
    ) -> LearningRoadmap | None:
        return self.db.scalar(
            select(LearningRoadmap).where(
                LearningRoadmap.id == roadmap_id,
                or_(
                    LearningRoadmap.tutor_id == user_id,
                    LearningRoadmap.parent_id == user_id,
                ),
            )
        )

    def get_roadmap_for_tutor(
        self, roadmap_id: UUID, tutor_id: UUID, *, for_update: bool = False
    ) -> LearningRoadmap | None:
        statement = select(LearningRoadmap).where(
            LearningRoadmap.id == roadmap_id,
            LearningRoadmap.tutor_id == tutor_id,
        )
        if for_update:
            statement = statement.with_for_update().execution_options(populate_existing=True)
        return self.db.scalar(statement)

    def list_reports(
        self, roadmap_id: UUID, *, page: int, page_size: int
    ) -> tuple[list[ProgressReport], int]:
        total = int(
            self.db.scalar(
                select(func.count(ProgressReport.id)).where(
                    ProgressReport.roadmap_id == roadmap_id
                )
            )
            or 0
        )
        offset = (page - 1) * page_size
        if total == 0 or offset >= total:
            return [], total
        statement = (
            select(ProgressReport)
            .where(ProgressReport.roadmap_id == roadmap_id)
            .order_by(
                ProgressReport.period_end.desc(),
                ProgressReport.generated_at.desc(),
                ProgressReport.id.desc(),
            )
            .offset(offset)
            .limit(page_size)
        )
        return list(self.db.scalars(statement)), total

    def session_summaries(
        self, roadmap_id: UUID, reports: Sequence[ProgressReport]
    ) -> dict[UUID, SessionSummary]:
        if not reports:
            return {}
        # Một truy vấn cho cả trang, kể cả các kỳ giao nhau hoặc chưa có buổi nào.
        periods = []
        for index, report in enumerate(reports):
            start, end = self._period_utc_bounds(report.period_start, report.period_end)
            periods.append(
                select(
                    literal(index).label("report_idx"),
                    literal(start).label("start_utc"),
                    literal(end).label("end_utc"),
                )
            )
        ranges = union_all(*periods).subquery()
        rows = self.db.execute(
            select(ranges.c.report_idx, *summary_columns())
            .select_from(ranges)
            .outerjoin(
                ClassSession,
                and_(
                    ClassSession.roadmap_id == roadmap_id,
                    ClassSession.scheduled_start_at >= ranges.c.start_utc,
                    ClassSession.scheduled_start_at < ranges.c.end_utc,
                ),
            )
            .group_by(ranges.c.report_idx)
        )
        return {reports[row.report_idx].id: to_summary(row) for row in rows}

    def list_plan_items(self, roadmap_id: UUID) -> list[RoadmapPlanItem]:
        statement = (
            select(RoadmapPlanItem)
            .where(RoadmapPlanItem.roadmap_id == roadmap_id)
            .order_by(RoadmapPlanItem.week_number.asc())
        )
        return list(self.db.scalars(statement))

    def list_plan_items_by_roadmaps(
        self, roadmap_ids: Sequence[UUID]
    ) -> dict[UUID, list[RoadmapPlanItem]]:
        if not roadmap_ids:
            return {}
        statement = (
            select(RoadmapPlanItem)
            .where(RoadmapPlanItem.roadmap_id.in_(roadmap_ids))
            .order_by(RoadmapPlanItem.roadmap_id.asc(), RoadmapPlanItem.week_number.asc())
        )
        grouped: dict[UUID, list[RoadmapPlanItem]] = defaultdict(list)
        for item in self.db.scalars(statement):
            grouped[item.roadmap_id].append(item)
        return dict(grouped)

    def count_completed_sessions(
        self, roadmap_id: UUID, *, period_start: date, period_end: date
    ) -> int:
        start_utc, end_exclusive_utc = self._period_utc_bounds(period_start, period_end)
        statement = select(func.count(ClassSession.id)).where(
            ClassSession.roadmap_id == roadmap_id,
            ClassSession.status == "Completed",
            ClassSession.scheduled_start_at >= start_utc,
            ClassSession.scheduled_start_at < end_exclusive_utc,
        )
        return self.db.scalar(statement) or 0

    def count_completed_sessions_by_roadmaps(
        self, roadmap_ids: Sequence[UUID], *, period_start: date, period_end: date
    ) -> dict[UUID, int]:
        if not roadmap_ids:
            return {}
        start_utc, end_exclusive_utc = self._period_utc_bounds(period_start, period_end)
        rows = self.db.execute(
            select(ClassSession.roadmap_id, func.count(ClassSession.id))
            .where(
                ClassSession.roadmap_id.in_(roadmap_ids),
                ClassSession.status == "Completed",
                ClassSession.scheduled_start_at >= start_utc,
                ClassSession.scheduled_start_at < end_exclusive_utc,
            )
            .group_by(ClassSession.roadmap_id)
        ).all()
        return {roadmap_id: int(count or 0) for roadmap_id, count in rows}

    def learning_evidence(self, roadmap_id: UUID, start: date, end: date):
        start_utc, end_utc = self._period_utc_bounds(start, end)
        sessions = self.db.execute(
            select(
                ClassSession.taught_content,
                ClassSession.homework,
                ClassSession.understanding_level,
                ClassSession.tutor_note,
            )
            .where(
                ClassSession.roadmap_id == roadmap_id,
                ClassSession.status == "Completed",
                ClassSession.scheduled_start_at >= start_utc,
                ClassSession.scheduled_start_at < end_utc,
            )
            .order_by(ClassSession.scheduled_start_at, ClassSession.id)
        ).all()
        assessments = self.db.execute(
            select(Assessment.title, Assessment.score, Assessment.target_score, Assessment.note)
            .where(
                Assessment.roadmap_id == roadmap_id,
                Assessment.test_date.between(start, end),
            )
            .order_by(Assessment.test_date, Assessment.created_at, Assessment.id)
        ).all()
        return sessions, assessments

    def list_assessment_scores(
        self, roadmap_id: UUID, *, period_start: date, period_end: date
    ) -> list[Decimal]:
        statement = select(Assessment.score).where(
            Assessment.roadmap_id == roadmap_id,
            Assessment.test_date >= period_start,
            Assessment.test_date <= period_end,
        )
        return list(self.db.scalars(statement))

    def list_assessment_scores_by_roadmaps(
        self, roadmap_ids: Sequence[UUID], *, period_start: date, period_end: date
    ) -> dict[UUID, list[Decimal]]:
        if not roadmap_ids:
            return {}
        rows = self.db.execute(
            select(Assessment.roadmap_id, Assessment.score).where(
                Assessment.roadmap_id.in_(roadmap_ids),
                Assessment.test_date >= period_start,
                Assessment.test_date <= period_end,
            )
        ).all()
        grouped: dict[UUID, list[Decimal]] = defaultdict(list)
        for roadmap_id, score in rows:
            grouped[roadmap_id].append(score)
        return dict(grouped)

    @staticmethod
    def _period_utc_bounds(period_start: date, period_end: date) -> tuple[datetime, datetime]:
        start_utc = datetime.combine(period_start, time.min, tzinfo=VIETNAM_TIMEZONE).astimezone(
            timezone.utc
        )
        end_exclusive_utc = datetime.combine(
            period_end + timedelta(days=1), time.min, tzinfo=VIETNAM_TIMEZONE
        ).astimezone(timezone.utc)
        return start_utc, end_exclusive_utc

    def add_report(self, report: ProgressReport) -> None:
        self.db.add(report)

    def try_insert_auto_report(self, report: ProgressReport) -> bool:
        try:
            with self.db.begin_nested():
                self.db.add(report)
                self.db.flush()
            return True
        except IntegrityError:
            return False

    def lock_roadmaps_due_weekly_report(
        self, *, period_start: date, period_end: date, limit: int
    ) -> list[LearningRoadmap]:
        existing_auto = exists(
            select(ProgressReport.id).where(
                and_(
                    ProgressReport.roadmap_id == LearningRoadmap.id,
                    ProgressReport.is_auto.is_(True),
                    ProgressReport.period_start == period_start,
                    ProgressReport.period_end == period_end,
                )
            )
        )
        statement = (
            select(LearningRoadmap)
            .where(
                LearningRoadmap.status == "Active",
                LearningRoadmap.start_date <= period_end,
                ~existing_auto,
            )
            .order_by(LearningRoadmap.created_at.asc(), LearningRoadmap.id.asc())
            .limit(limit)
            .with_for_update(skip_locked=True)
            .execution_options(populate_existing=True)
        )
        return list(self.db.scalars(statement))

    def lock_roadmaps_due_behind_alert(
        self, *, today_vn: date, limit: int
    ) -> list[LearningRoadmap]:
        max_start_date = today_vn - timedelta(days=21)
        overdue_item_exists = exists(
            select(RoadmapPlanItem.id).where(
                and_(
                    RoadmapPlanItem.roadmap_id == LearningRoadmap.id,
                    RoadmapPlanItem.is_done.is_(False),
                    RoadmapPlanItem.behind_alerted_at.is_(None),
                    AddDays(
                        LearningRoadmap.start_date,
                        RoadmapPlanItem.week_number * 7 + 14,
                    )
                    <= today_vn,
                )
            )
        )
        statement = (
            select(LearningRoadmap)
            .where(
                LearningRoadmap.status == "Active",
                LearningRoadmap.start_date <= max_start_date,
                overdue_item_exists,
            )
            .order_by(LearningRoadmap.created_at.asc(), LearningRoadmap.id.asc())
            .limit(limit)
            .with_for_update(skip_locked=True)
            .execution_options(populate_existing=True)
        )
        return list(self.db.scalars(statement))

    def mark_overdue_plan_items_behind_alerted(
        self,
        roadmap: LearningRoadmap,
        *,
        today_vn: date,
        now: datetime,
    ) -> list[int]:
        max_overdue_week = ((today_vn - roadmap.start_date).days - 14) // 7
        if max_overdue_week < 1:
            return []
        statement = (
            update(RoadmapPlanItem)
            .where(
                RoadmapPlanItem.roadmap_id == roadmap.id,
                RoadmapPlanItem.is_done.is_(False),
                RoadmapPlanItem.behind_alerted_at.is_(None),
                RoadmapPlanItem.week_number <= max_overdue_week,
            )
            .values(behind_alerted_at=now)
            .returning(RoadmapPlanItem.week_number)
            .execution_options(synchronize_session=False)
        )
        return sorted(int(week) for week in self.db.scalars(statement))

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()
