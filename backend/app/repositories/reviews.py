from datetime import datetime
from uuid import UUID

from sqlalchemy import exists, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.db.models import ClassSession, LearningRoadmap, Review


class ReviewRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_roadmap_for_participant(
        self, roadmap_id: UUID, user_id: UUID, *, for_update: bool = False
    ) -> LearningRoadmap | None:
        statement = (
            select(LearningRoadmap)
            .where(
                LearningRoadmap.id == roadmap_id,
                (LearningRoadmap.tutor_id == user_id) | (LearningRoadmap.parent_id == user_id),
            )
            .execution_options(populate_existing=True)
        )
        if for_update:
            statement = statement.with_for_update()
        else:
            statement = statement.options(
                joinedload(LearningRoadmap.tutor),
                joinedload(LearningRoadmap.parent),
            )
        return self.db.scalar(statement)

    def has_completed_session(self, roadmap_id: UUID) -> bool:
        return bool(
            self.db.scalar(
                select(
                    exists().where(
                        ClassSession.roadmap_id == roadmap_id,
                        ClassSession.status == "Completed",
                    )
                )
            )
        )

    def list_by_roadmap(self, roadmap_id: UUID) -> list[Review]:
        statement = (
            select(Review)
            .options(joinedload(Review.reviewer))
            .where(Review.roadmap_id == roadmap_id)
            .order_by(Review.created_at.asc(), Review.id.asc())
        )
        return list(self.db.scalars(statement))

    def get_by_roadmap_and_reviewer(self, roadmap_id: UUID, reviewer_id: UUID) -> Review | None:
        return self.db.scalar(
            select(Review).where(
                Review.roadmap_id == roadmap_id,
                Review.reviewer_id == reviewer_id,
            )
        )

    def get_with_relations(self, review_id: UUID) -> Review | None:
        statement = (
            select(Review)
            .options(
                joinedload(Review.roadmap),
                joinedload(Review.reviewer),
                joinedload(Review.reviewee),
            )
            .where(Review.id == review_id)
            .execution_options(populate_existing=True)
        )
        return self.db.scalar(statement)

    def try_insert(self, review: Review) -> bool:
        savepoint = self.db.begin_nested()
        try:
            self.db.add(review)
            self.db.flush()
            savepoint.commit()
            return True
        except IntegrityError:
            savepoint.rollback()
            return False

    def set_reply_if_unreplied(
        self, review_id: UUID, reviewee_id: UUID, reply: str, replied_at: datetime
    ) -> bool:
        result = self.db.execute(
            update(Review)
            .where(
                Review.id == review_id,
                Review.reviewee_id == reviewee_id,
                Review.reply.is_(None),
            )
            .values(reply=reply, replied_at=replied_at)
        )
        return result.rowcount > 0

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()
