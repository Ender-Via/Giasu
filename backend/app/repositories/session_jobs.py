from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.models import ClassSession, LearningRoadmap


class SessionJobRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def lock_due_upcoming_sessions(
        self,
        *,
        now: datetime,
        horizon: datetime,
        limit: int,
    ) -> list[tuple[ClassSession, LearningRoadmap]]:
        statement = (
            select(ClassSession, LearningRoadmap)
            .join(LearningRoadmap, ClassSession.roadmap_id == LearningRoadmap.id)
            .where(
                ClassSession.status == "Scheduled",
                LearningRoadmap.status == "Active",
                ClassSession.scheduled_start_at > now,
                ClassSession.scheduled_start_at <= horizon,
                ClassSession.reminder_sent_at.is_(None),
            )
            .order_by(ClassSession.scheduled_start_at.asc(), ClassSession.id.asc())
            .limit(limit)
            .with_for_update(of=ClassSession, skip_locked=True)
            .execution_options(populate_existing=True)
        )
        return [(row[0], row[1]) for row in self.db.execute(statement).all()]

    def mark_many_reminded(
        self,
        session_ids: Sequence[UUID],
        *,
        now: datetime,
        horizon: datetime,
    ) -> set[UUID]:
        if not session_ids:
            return set()
        statement = (
            update(ClassSession)
            .where(
                ClassSession.id.in_(session_ids),
                ClassSession.status == "Scheduled",
                ClassSession.scheduled_start_at > now,
                ClassSession.scheduled_start_at <= horizon,
                ClassSession.reminder_sent_at.is_(None),
            )
            .values(reminder_sent_at=now)
            .returning(ClassSession.id)
            .execution_options(synchronize_session=False)
        )
        return set(self.db.scalars(statement))

    def lock_due_auto_confirm_sessions(
        self,
        *,
        cutoff: datetime,
        limit: int,
    ) -> list[tuple[ClassSession, LearningRoadmap]]:
        statement = (
            select(ClassSession, LearningRoadmap)
            .join(LearningRoadmap, ClassSession.roadmap_id == LearningRoadmap.id)
            .where(
                ClassSession.status == "PendingConfirm",
                ClassSession.recorded_at.is_not(None),
                ClassSession.scheduled_end_at <= cutoff,
                ClassSession.recorded_at <= cutoff,
            )
            .order_by(ClassSession.recorded_at.asc(), ClassSession.id.asc())
            .limit(limit)
            .with_for_update(of=ClassSession, skip_locked=True)
            .execution_options(populate_existing=True)
        )
        return [(row[0], row[1]) for row in self.db.execute(statement).all()]

    def confirm_many(
        self,
        session_ids: Sequence[UUID],
        *,
        cutoff: datetime,
        now: datetime,
    ) -> set[UUID]:
        if not session_ids:
            return set()
        statement = (
            update(ClassSession)
            .where(
                ClassSession.id.in_(session_ids),
                ClassSession.status == "PendingConfirm",
                ClassSession.recorded_at.is_not(None),
                ClassSession.scheduled_end_at <= cutoff,
                ClassSession.recorded_at <= cutoff,
            )
            .values(status="Completed", confirmed_at=now, updated_at=now)
            .returning(ClassSession.id)
            .execution_options(synchronize_session=False)
        )
        return set(self.db.scalars(statement))

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()
