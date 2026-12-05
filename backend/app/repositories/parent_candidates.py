from datetime import datetime
from uuid import UUID

from sqlalchemy import case, func, select, update
from sqlalchemy.orm import Session, selectinload

from app.core.recruitment_status import TutorApplicationStatus
from app.db.models import Tutor, TutorApplication, TutorProfile, TutorProfileEvidence, TutorRequest
from app.schemas.tutor_applications import ApplicationQuery


class ParentCandidateRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def find_owned_request_id(self, parent_id: UUID, application_id: UUID) -> UUID | None:
        return self.db.scalar(
            select(TutorRequest.id)
            .join(TutorApplication, TutorApplication.request_id == TutorRequest.id)
            .where(TutorRequest.parent_id == parent_id, TutorApplication.id == application_id)
        )

    def lock_application(self, request_id: UUID, application_id: UUID) -> TutorApplication | None:
        return self.db.scalar(
            select(TutorApplication)
            .where(TutorApplication.request_id == request_id, TutorApplication.id == application_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

    def list_for_request(
        self, request_id: UUID, query: ApplicationQuery
    ) -> tuple[list[tuple[TutorApplication, int]], int]:
        filters = [TutorApplication.request_id == request_id]
        if query.status is not None:
            filters.append(TutorApplication.status == query.status)
        total = self.db.scalar(select(func.count()).select_from(TutorApplication).where(*filters))
        open_first = case((TutorApplication.status.in_(TutorApplicationStatus.OPEN), 0), else_=1)
        statement = (
            self._with_profile()
            .where(*filters)
            .order_by(open_first, TutorApplication.created_at, TutorApplication.id)
            .offset((query.page - 1) * query.pageSize)
            .limit(query.pageSize)
        )
        return [(app, count) for app, count in self.db.execute(statement)], total or 0

    def get_detail(self, request_id: UUID, application_id: UUID) -> tuple[TutorApplication, int]:
        statement = self._with_profile().where(
            TutorApplication.request_id == request_id, TutorApplication.id == application_id
        )
        application, count = self.db.execute(statement).one()
        return application, count

    def transition(
        self, application_id: UUID, before: str, after: str, now: datetime, **fields: object
    ) -> bool:
        result = self.db.execute(
            update(TutorApplication)
            .where(TutorApplication.id == application_id, TutorApplication.status == before)
            .values(status=after, updated_at=now, **fields)
        )
        return result.rowcount > 0

    @staticmethod
    def _with_profile():
        evidence_count = (
            select(func.count())
            .select_from(TutorProfileEvidence)
            .where(TutorProfileEvidence.profile_id == TutorApplication.profile_id)
            .correlate(TutorApplication)
            .scalar_subquery()
        )
        return select(TutorApplication, evidence_count).options(
            selectinload(TutorApplication.tutor).joinedload(Tutor.user),
            selectinload(TutorApplication.profile).selectinload(TutorProfile.subjects),
        )
