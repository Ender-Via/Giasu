from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import ColumnElement, and_, case, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.constants import AUDIT_CANCEL_AFTER_ROADMAP_END
from app.db.models import (
    AuditLog,
    ClassSession,
    LearningRoadmap,
    Parent,
    Review,
    Tutor,
    ViolationReport,
    WorkerJobState,
)


def _counted_cancellation() -> ColumnElement[bool]:
    """Buổi hủy tính vào tỷ lệ hoàn thành; bỏ qua buổi tự hủy do kết thúc lộ trình."""
    cancelled_by_roadmap_end = (
        select(AuditLog.id)
        .where(
            AuditLog.entity == "ClassSession",
            AuditLog.entity_id == ClassSession.id,
            AuditLog.action == AUDIT_CANCEL_AFTER_ROADMAP_END,
        )
        .correlate(ClassSession)
        .exists()
    )
    return and_(ClassSession.status == "Cancelled", ~cancelled_by_roadmap_end)


class ReputationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_tutor(self, user_id: UUID, *, for_update: bool = False) -> Tutor | None:
        statement = select(Tutor).where(Tutor.user_id == user_id)
        if for_update:
            statement = statement.with_for_update()
        return self.db.scalar(statement)

    def get_parent(self, user_id: UUID, *, for_update: bool = False) -> Parent | None:
        statement = select(Parent).where(Parent.user_id == user_id)
        if for_update:
            statement = statement.with_for_update()
        return self.db.scalar(statement)

    def get_role_profile(self, user_id: UUID, *, for_update: bool = False) -> Tutor | Parent | None:
        tutor = self.get_tutor(user_id, for_update=for_update)
        if tutor is not None:
            return tutor
        return self.get_parent(user_id, for_update=for_update)

    def get_review_stats(self, user_id: UUID) -> tuple[int, Decimal | None]:
        row = self.db.execute(
            select(func.count(Review.id), func.avg(Review.stars)).where(
                Review.reviewee_id == user_id
            )
        ).one()
        count = int(row[0] or 0)
        avg_stars = Decimal(str(row[1])) if row[1] is not None else None
        return count, avg_stars

    def get_session_counts(self, user_id: UUID) -> tuple[int, int]:
        row = self.db.execute(
            select(
                func.coalesce(
                    func.sum(case((ClassSession.status == "Completed", 1), else_=0)), 0
                ),
                func.coalesce(
                    func.sum(case((_counted_cancellation(), 1), else_=0)), 0
                ),
            )
            .select_from(ClassSession)
            .join(LearningRoadmap, LearningRoadmap.id == ClassSession.roadmap_id)
            .where(
                or_(
                    LearningRoadmap.tutor_id == user_id,
                    LearningRoadmap.parent_id == user_id,
                )
            )
        ).one()
        return int(row[0] or 0), int(row[1] or 0)

    def count_resolved_violations(self, user_id: UUID) -> int:
        count = self.db.scalar(
            select(func.count(ViolationReport.id)).where(
                ViolationReport.reported_user_id == user_id,
                ViolationReport.status == "Resolved",
            )
        )
        return int(count or 0)

    def lock_or_create_job_state(
        self, job_name: str, *, initial_date: date, initial_at: datetime
    ) -> WorkerJobState:
        state = self.db.scalar(
            select(WorkerJobState).where(WorkerJobState.job_name == job_name).with_for_update()
        )
        if state is not None:
            return state

        savepoint = self.db.begin_nested()
        try:
            state = WorkerJobState(
                job_name=job_name,
                last_run_date=initial_date,
                last_run_at=initial_at,
            )
            self.db.add(state)
            self.db.flush()
            savepoint.commit()
            return state
        except IntegrityError:
            savepoint.rollback()
            loaded = self.db.scalar(
                select(WorkerJobState).where(WorkerJobState.job_name == job_name).with_for_update()
            )
            assert loaded is not None
            return loaded

    def list_nightly_targets(self) -> tuple[list[Tutor], list[Parent]]:
        # Đánh giá luôn gắn với lộ trình nên người chưa có lộ trình không thể có điểm.
        roadmap_tutors = select(LearningRoadmap.tutor_id.label("user_id")).distinct()
        roadmap_parents = select(LearningRoadmap.parent_id.label("user_id")).distinct()

        tutors = list(
            self.db.scalars(
                select(Tutor)
                .where(Tutor.user_id.in_(roadmap_tutors))
                .order_by(Tutor.user_id.asc())
                .with_for_update()
            )
        )
        parents = list(
            self.db.scalars(
                select(Parent)
                .where(Parent.user_id.in_(roadmap_parents))
                .order_by(Parent.user_id.asc())
                .with_for_update()
            )
        )
        return tutors, parents

    def get_bulk_review_stats(self, user_ids: set[UUID]) -> dict[UUID, tuple[int, Decimal]]:
        if not user_ids:
            return {}
        rows = self.db.execute(
            select(Review.reviewee_id, func.count(Review.id), func.avg(Review.stars))
            .where(Review.reviewee_id.in_(user_ids))
            .group_by(Review.reviewee_id)
        ).all()
        return {
            row[0]: (int(row[1] or 0), Decimal(str(row[2])))
            for row in rows
            if row[2] is not None
        }

    def get_bulk_session_counts(self, user_ids: set[UUID]) -> dict[UUID, tuple[int, int]]:
        if not user_ids:
            return {}
        tutor_rows = self.db.execute(
            select(
                LearningRoadmap.tutor_id,
                func.coalesce(
                    func.sum(case((ClassSession.status == "Completed", 1), else_=0)), 0
                ),
                func.coalesce(
                    func.sum(case((_counted_cancellation(), 1), else_=0)), 0
                ),
            )
            .select_from(ClassSession)
            .join(LearningRoadmap, LearningRoadmap.id == ClassSession.roadmap_id)
            .where(LearningRoadmap.tutor_id.in_(user_ids))
            .group_by(LearningRoadmap.tutor_id)
        ).all()
        parent_rows = self.db.execute(
            select(
                LearningRoadmap.parent_id,
                func.coalesce(
                    func.sum(case((ClassSession.status == "Completed", 1), else_=0)), 0
                ),
                func.coalesce(
                    func.sum(case((_counted_cancellation(), 1), else_=0)), 0
                ),
            )
            .select_from(ClassSession)
            .join(LearningRoadmap, LearningRoadmap.id == ClassSession.roadmap_id)
            .where(LearningRoadmap.parent_id.in_(user_ids))
            .group_by(LearningRoadmap.parent_id)
        ).all()

        counts: dict[UUID, tuple[int, int]] = {}
        for uid, completed, cancelled in (*tutor_rows, *parent_rows):
            prev_completed, prev_cancelled = counts.get(uid, (0, 0))
            counts[uid] = (
                prev_completed + int(completed or 0),
                prev_cancelled + int(cancelled or 0),
            )
        return counts

    def get_bulk_resolved_violations(self, user_ids: set[UUID]) -> dict[UUID, int]:
        if not user_ids:
            return {}
        rows = self.db.execute(
            select(ViolationReport.reported_user_id, func.count(ViolationReport.id))
            .where(
                ViolationReport.reported_user_id.in_(user_ids),
                ViolationReport.status == "Resolved",
            )
            .group_by(ViolationReport.reported_user_id)
        ).all()
        return {row[0]: int(row[1] or 0) for row in rows}

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()
