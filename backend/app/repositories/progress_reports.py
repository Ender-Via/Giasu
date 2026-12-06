from collections.abc import Sequence
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import and_, exists, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.clock import VIETNAM_TIMEZONE
from app.db.models import Assessment, ClassSession, LearningRoadmap, ProgressReport, RoadmapPlanItem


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

    def get_roadmap_for_tutor(self, roadmap_id: UUID, tutor_id: UUID) -> LearningRoadmap | None:
        return self.db.scalar(
            select(LearningRoadmap).where(
                LearningRoadmap.id == roadmap_id,
                LearningRoadmap.tutor_id == tutor_id,
            )
        )

    def list_reports(
        self, roadmap_id: UUID, *, page: int, page_size: int
    ) -> tuple[list[ProgressReport], int]:
        base = select(ProgressReport).where(ProgressReport.roadmap_id == roadmap_id)
        total = self.db.scalar(select(func.count()).select_from(base.subquery())) or 0
        statement = (
            base.order_by(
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

    def list_unalerted_active_plan_rows(
        self, *, max_start_date: date
    ) -> list[tuple[UUID, date, UUID, int]]:
        statement = (
            select(
                LearningRoadmap.id,
                LearningRoadmap.start_date,
                RoadmapPlanItem.id,
                RoadmapPlanItem.week_number,
            )
            .join(RoadmapPlanItem, RoadmapPlanItem.roadmap_id == LearningRoadmap.id)
            .where(
                LearningRoadmap.status == "Active",
                LearningRoadmap.start_date <= max_start_date,
                RoadmapPlanItem.is_done.is_(False),
                RoadmapPlanItem.behind_alerted_at.is_(None),
            )
            .order_by(LearningRoadmap.id.asc(), RoadmapPlanItem.week_number.asc())
        )
        return [(row[0], row[1], row[2], row[3]) for row in self.db.execute(statement).all()]

    def lock_active_roadmaps_by_ids(self, roadmap_ids: Sequence[UUID]) -> list[LearningRoadmap]:
        if not roadmap_ids:
            return []
        statement = (
            select(LearningRoadmap)
            .where(
                LearningRoadmap.id.in_(roadmap_ids),
                LearningRoadmap.status == "Active",
            )
            .order_by(LearningRoadmap.id.asc())
            .with_for_update(skip_locked=True)
            .execution_options(populate_existing=True)
        )
        return list(self.db.scalars(statement))

    def mark_plan_items_behind_alerted(
        self,
        roadmap_id: UUID,
        item_ids: Sequence[UUID],
        *,
        now: datetime,
    ) -> list[int]:
        if not item_ids:
            return []
        statement = (
            update(RoadmapPlanItem)
            .where(
                RoadmapPlanItem.id.in_(item_ids),
                RoadmapPlanItem.roadmap_id == roadmap_id,
                RoadmapPlanItem.is_done.is_(False),
                RoadmapPlanItem.behind_alerted_at.is_(None),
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
