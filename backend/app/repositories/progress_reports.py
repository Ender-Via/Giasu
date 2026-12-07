from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import Date, and_, exists, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.core.clock import VIETNAM_TIMEZONE
from app.db.models import Assessment, ClassSession, LearningRoadmap, ProgressReport, RoadmapPlanItem


class _AddDays(ColumnElement[date]):
    """Biểu thức cộng số ngày vào cột Date tương thích cả PostgreSQL và SQLite."""

    type = Date()
    inherit_cache = True

    def __init__(self, base_date: ColumnElement[date], days: ColumnElement[int]) -> None:
        self.base_date = base_date
        self.days = days


@compiles(_AddDays, "postgresql")
def _compile_add_days_postgresql(element: _AddDays, compiler: Any, **kw: Any) -> str:
    base_sql = compiler.process(element.base_date, **kw)
    days_sql = compiler.process(element.days, **kw)
    return f"({base_sql} + ({days_sql}))"


@compiles(_AddDays, "sqlite")
def _compile_add_days_sqlite(element: _AddDays, compiler: Any, **kw: Any) -> str:
    base_sql = compiler.process(element.base_date, **kw)
    days_sql = compiler.process(element.days, **kw)
    return f"date({base_sql}, '+' || ({days_sql}) || ' days')"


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
        total = (
            self.db.scalar(
                select(func.count(ProgressReport.id)).where(
                    ProgressReport.roadmap_id == roadmap_id
                )
            )
            or 0
        )
        statement = (
            select(ProgressReport)
            .where(ProgressReport.roadmap_id == roadmap_id)
            .order_by(
                ProgressReport.period_end.desc(),
                ProgressReport.generated_at.desc(),
                ProgressReport.id.desc(),
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self.db.scalars(statement)), total

    def list_plan_items(self, roadmap_id: UUID) -> list[RoadmapPlanItem]:
        statement = (
            select(RoadmapPlanItem)
            .where(RoadmapPlanItem.roadmap_id == roadmap_id)
            .order_by(RoadmapPlanItem.week_number.asc())
        )
        return list(self.db.scalars(statement))

    def count_completed_sessions(
        self, roadmap_id: UUID, *, period_start: date, period_end: date
    ) -> int:
        start_utc = datetime.combine(period_start, time.min, tzinfo=VIETNAM_TIMEZONE).astimezone(
            timezone.utc
        )
        end_exclusive_utc = datetime.combine(
            period_end + timedelta(days=1), time.min, tzinfo=VIETNAM_TIMEZONE
        ).astimezone(timezone.utc)
        statement = select(func.count(ClassSession.id)).where(
            ClassSession.roadmap_id == roadmap_id,
            ClassSession.status == "Completed",
            ClassSession.scheduled_start_at >= start_utc,
            ClassSession.scheduled_start_at < end_exclusive_utc,
        )
        return self.db.scalar(statement) or 0

    def list_assessment_scores(
        self, roadmap_id: UUID, *, period_start: date, period_end: date
    ) -> list[Decimal]:
        statement = select(Assessment.score).where(
            Assessment.roadmap_id == roadmap_id,
            Assessment.test_date >= period_start,
            Assessment.test_date <= period_end,
        )
        return list(self.db.scalars(statement))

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
                    _AddDays(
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
