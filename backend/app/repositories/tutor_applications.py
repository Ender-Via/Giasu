from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, joinedload

from app.core.recruitment_status import TutorApplicationStatus
from app.db.models import TutorApplication, TutorRequest
from app.schemas.tutor_applications import ApplicationQuery


class TutorApplicationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def count_waiting(self, tutor_id: UUID) -> int:
        statement = (
            select(func.count())
            .select_from(TutorApplication)
            .where(
                TutorApplication.tutor_id == tutor_id,
                TutorApplication.status.in_(TutorApplicationStatus.WAITING),
            )
        )
        return self.db.scalar(statement) or 0

    def list_for_tutor(
        self, tutor_id: UUID, query: ApplicationQuery
    ) -> tuple[list[TutorApplication], int]:
        filters = [TutorApplication.tutor_id == tutor_id]
        if query.status is not None:
            filters.append(TutorApplication.status == query.status)
        total = (
            self.db.scalar(select(func.count()).select_from(TutorApplication).where(*filters)) or 0
        )
        statement = (
            self._details()
            .where(*filters)
            .order_by(TutorApplication.updated_at.desc(), TutorApplication.id.desc())
            .offset((query.page - 1) * query.pageSize)
            .limit(query.pageSize)
        )
        return list(self.db.scalars(statement)), total

    def get_for_tutor(
        self, tutor_id: UUID, application_id: UUID, *, for_update: bool = False
    ) -> TutorApplication | None:
        if for_update:
            statement = (
                select(TutorApplication).with_for_update().execution_options(populate_existing=True)
            )
        else:
            statement = self._details()
        return self.db.scalar(
            statement.where(
                TutorApplication.tutor_id == tutor_id, TutorApplication.id == application_id
            )
        )

    def withdraw(self, tutor_id: UUID, application_id: UUID, previous: str, now: datetime) -> bool:
        result = self.db.execute(
            update(TutorApplication)
            .where(
                TutorApplication.tutor_id == tutor_id,
                TutorApplication.id == application_id,
                TutorApplication.status == previous,
            )
            .values(status=TutorApplicationStatus.WITHDRAWN, updated_at=now)
        )
        return result.rowcount > 0

    def add(self, application: TutorApplication) -> None:
        self.db.add(application)

    def commit(self) -> None:
        self.db.commit()

    @staticmethod
    def _details():
        return select(TutorApplication).options(
            joinedload(TutorApplication.profile),
            joinedload(TutorApplication.request).joinedload(TutorRequest.student),
            joinedload(TutorApplication.request).joinedload(TutorRequest.subject),
        )
