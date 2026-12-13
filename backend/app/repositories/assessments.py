from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.db.models import Assessment, LearningRoadmap


class AssessmentRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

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

    def get_assessment_roadmap_id(self, assessment_id: UUID, tutor_id: UUID) -> UUID | None:
        return self.db.scalar(
            select(Assessment.roadmap_id)
            .join(LearningRoadmap, Assessment.roadmap_id == LearningRoadmap.id)
            .where(
                Assessment.id == assessment_id,
                LearningRoadmap.tutor_id == tutor_id,
            )
        )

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

    def get_assessment_for_tutor(
        self, assessment_id: UUID, tutor_id: UUID, *, for_update: bool = False
    ) -> tuple[Assessment, LearningRoadmap] | None:
        statement = (
            select(Assessment, LearningRoadmap)
            .join(LearningRoadmap, Assessment.roadmap_id == LearningRoadmap.id)
            .where(
                Assessment.id == assessment_id,
                LearningRoadmap.tutor_id == tutor_id,
            )
        )
        if for_update:
            statement = statement.with_for_update(of=Assessment).execution_options(
                populate_existing=True
            )
        row = self.db.execute(statement).one_or_none()
        if row is None:
            return None
        return row[0], row[1]

    def update_assessment_fields(
        self,
        assessment_id: UUID,
        *,
        title: str,
        test_date: date,
        score: Decimal,
        target_score: Decimal | None,
        note: str | None,
        updated_at: datetime,
    ) -> None:
        # Ghi đủ toàn bộ cột của PUT trong một câu UPDATE để tránh ghi đè một phần.
        self.db.execute(
            update(Assessment)
            .where(Assessment.id == assessment_id)
            .values(
                title=title,
                test_date=test_date,
                score=score,
                target_score=target_score,
                note=note,
                updated_at=updated_at,
            )
        )

    def list_by_roadmap(self, roadmap_id: UUID) -> list[Assessment]:
        statement = (
            select(Assessment)
            .where(Assessment.roadmap_id == roadmap_id)
            .order_by(Assessment.test_date.asc(), Assessment.created_at.asc(), Assessment.id.asc())
        )
        return list(self.db.scalars(statement))

    def add(self, assessment: Assessment) -> None:
        self.db.add(assessment)

    def commit(self) -> None:
        self.db.commit()
