from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import Assessment, LearningRoadmap


class AssessmentRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_roadmap_for_tutor(self, roadmap_id: UUID, tutor_id: UUID) -> LearningRoadmap | None:
        return self.db.scalar(
            select(LearningRoadmap).where(
                LearningRoadmap.id == roadmap_id,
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
        self, assessment_id: UUID, tutor_id: UUID
    ) -> tuple[Assessment, LearningRoadmap] | None:
        row = self.db.execute(
            select(Assessment, LearningRoadmap)
            .join(LearningRoadmap, Assessment.roadmap_id == LearningRoadmap.id)
            .where(
                Assessment.id == assessment_id,
                LearningRoadmap.tutor_id == tutor_id,
            )
        ).one_or_none()
        if row is None:
            return None
        return row[0], row[1]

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
