from datetime import datetime
from uuid import UUID

from sqlalchemy import case, exists, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.constants import ReputationFlagKind
from app.db.models import ReputationFlag, Review, Tutor


class ReputationFlagRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_tutor_rating_counts(self, tutor_id: UUID) -> tuple[int, int]:
        row = self.db.execute(
            select(
                func.count(Review.id),
                func.coalesce(func.sum(case((Review.stars == 1, 1), else_=0)), 0),
            ).where(Review.reviewee_id == tutor_id)
        ).one()
        return int(row[0] or 0), int(row[1] or 0)

    def has_open_low_rating_flag(self, tutor_id: UUID) -> bool:
        return bool(
            self.db.scalar(
                select(
                    exists().where(
                        ReputationFlag.tutor_id == tutor_id,
                        ReputationFlag.kind == ReputationFlagKind.LOW_RATING,
                        ReputationFlag.handled_at.is_(None),
                    )
                )
            )
        )

    def has_handled_low_rating_flag(self, tutor_id: UUID) -> bool:
        return bool(
            self.db.scalar(
                select(
                    exists().where(
                        ReputationFlag.tutor_id == tutor_id,
                        ReputationFlag.kind == ReputationFlagKind.LOW_RATING,
                        ReputationFlag.handled_at.is_not(None),
                    )
                )
            )
        )

    def try_insert(self, flag: ReputationFlag) -> bool:
        savepoint = self.db.begin_nested()
        try:
            self.db.add(flag)
            self.db.flush()
            savepoint.commit()
            return True
        except IntegrityError:
            savepoint.rollback()
            return False

    def get_by_id(self, flag_id: UUID) -> ReputationFlag | None:
        statement = (
            select(ReputationFlag)
            .options(
                joinedload(ReputationFlag.tutor).joinedload(Tutor.user),
                joinedload(ReputationFlag.handler),
            )
            .where(ReputationFlag.id == flag_id)
            .execution_options(populate_existing=True)
        )
        return self.db.scalar(statement)

    def list_flags(
        self, *, handled: bool, page: int, page_size: int
    ) -> tuple[list[ReputationFlag], int]:
        condition = (
            ReputationFlag.handled_at.is_not(None)
            if handled
            else ReputationFlag.handled_at.is_(None)
        )
        total = int(
            self.db.scalar(select(func.count(ReputationFlag.id)).where(condition)) or 0
        )
        offset = (page - 1) * page_size
        if total == 0 or offset >= total:
            return [], total
        order_clauses = (
            (
                ReputationFlag.handled_at.desc(),
                ReputationFlag.created_at.desc(),
                ReputationFlag.id.desc(),
            )
            if handled
            else (ReputationFlag.created_at.asc(), ReputationFlag.id.asc())
        )
        statement = (
            select(ReputationFlag)
            .options(
                joinedload(ReputationFlag.tutor).joinedload(Tutor.user),
                joinedload(ReputationFlag.handler),
            )
            .where(condition)
            .order_by(*order_clauses)
            .offset(offset)
            .limit(page_size)
        )
        return list(self.db.scalars(statement)), total

    def get_bulk_tutor_rating_counts(self, tutor_ids: set[UUID]) -> dict[UUID, tuple[int, int]]:
        if not tutor_ids:
            return {}
        rows = self.db.execute(
            select(
                Review.reviewee_id,
                func.count(Review.id),
                func.coalesce(func.sum(case((Review.stars == 1, 1), else_=0)), 0),
            )
            .where(Review.reviewee_id.in_(tutor_ids))
            .group_by(Review.reviewee_id)
        ).all()
        return {row[0]: (int(row[1] or 0), int(row[2] or 0)) for row in rows}

    def list_reviews_for_tutor(
        self, tutor_id: UUID, *, page: int, page_size: int
    ) -> tuple[list[Review], int]:
        total = int(
            self.db.scalar(
                select(func.count(Review.id)).where(Review.reviewee_id == tutor_id)
            )
            or 0
        )
        offset = (page - 1) * page_size
        if total == 0 or offset >= total:
            return [], total
        statement = (
            select(Review)
            .options(joinedload(Review.reviewer))
            .where(Review.reviewee_id == tutor_id)
            .order_by(Review.created_at.desc(), Review.id.desc())
            .offset(offset)
            .limit(page_size)
        )
        return list(self.db.scalars(statement)), total

    def mark_handled_if_open(
        self, flag_id: UUID, *, admin_id: UUID, note: str, handled_at: datetime
    ) -> bool:
        result = self.db.execute(
            update(ReputationFlag)
            .where(
                ReputationFlag.id == flag_id,
                ReputationFlag.handled_at.is_(None),
            )
            .values(
                handled_at=handled_at,
                handled_by=admin_id,
                handling_note=note,
            )
        )
        return result.rowcount > 0

    def commit(self) -> None:
        self.db.commit()
