from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Tutor


class TutorAvatarRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, tutor_id: UUID, *, for_update: bool = False) -> Tutor | None:
        statement = select(Tutor).where(Tutor.user_id == tutor_id)
        if for_update:
            statement = statement.with_for_update().execution_options(populate_existing=True)
        return self.db.scalar(statement)

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()
