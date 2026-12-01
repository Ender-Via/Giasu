from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.core.recruitment_status import TutorRequestStatus
from app.db.models import TutorRequest


class RequestExpiryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def lock_due_requests(self, *, now: datetime, limit: int) -> list[TutorRequest]:
        statement = (
            select(TutorRequest)
            .where(
                TutorRequest.status == TutorRequestStatus.RECRUITING,
                TutorRequest.expires_at.is_not(None),
                TutorRequest.expires_at <= now,
                TutorRequest.expiry_reminded_at.is_(None),
            )
            .options(selectinload(TutorRequest.subject))
            .order_by(TutorRequest.expires_at.asc(), TutorRequest.id.asc())
            .limit(limit)
            .with_for_update(skip_locked=True)
            .execution_options(populate_existing=True)
        )
        return list(self.db.scalars(statement))

    def mark_many_reminded(self, request_ids: Sequence[UUID], *, now: datetime) -> set[UUID]:
        if not request_ids:
            return set()
        statement = (
            update(TutorRequest)
            .where(
                TutorRequest.id.in_(request_ids),
                TutorRequest.status == TutorRequestStatus.RECRUITING,
                TutorRequest.expires_at.is_not(None),
                TutorRequest.expires_at <= now,
                TutorRequest.expiry_reminded_at.is_(None),
            )
            .values(expiry_reminded_at=now)
            .returning(TutorRequest.id)
            .execution_options(synchronize_session=False)
        )
        return set(self.db.scalars(statement))

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()
