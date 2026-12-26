from datetime import datetime
from uuid import UUID

from sqlalchemy import case, func, select, update
from sqlalchemy.orm import Session, selectinload

from app.core.constants import VerificationStatus
from app.core.recruitment_status import TutorApplicationStatus
from app.db.models import (
    ClassSession,
    Conversation,
    LearningRoadmap,
    Review,
    StudentVerification,
    Tutor,
    TutorApplication,
    TutorProfile,
    TutorProfileEvidence,
    TutorRequest,
)
from app.schemas.parent_candidates import CandidateQuery
from app.schemas.tutor_applications import ApplicationQuery


class ParentCandidateRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def owns_request(self, parent_id: UUID, request_id: UUID) -> bool:
        return (
            self.db.scalar(
                select(TutorRequest.id).where(
                    TutorRequest.id == request_id, TutorRequest.parent_id == parent_id
                )
            )
            is not None
        )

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

    def list_for_request_with_conversations(
        self, request_id: UUID, query: ApplicationQuery
    ) -> tuple[list[tuple[TutorApplication, int, UUID | None]], int]:
        filters = [TutorApplication.request_id == request_id]
        if query.status is not None:
            filters.append(TutorApplication.status == query.status)
        if isinstance(query, CandidateQuery) and query.group is not None:
            groups = {
                "waiting": ("Pending", "Viewed"),
                "trial": ("TrialInvited",),
                "closed": ("Hired", "NotHired", "Rejected", "Withdrawn"),
            }
            filters.append(TutorApplication.status.in_(groups[query.group]))
        total = int(
            self.db.scalar(select(func.count()).select_from(TutorApplication).where(*filters)) or 0
        )
        offset = (query.page - 1) * query.pageSize
        if total == 0 or offset >= total:
            return [], total
        open_first = case((TutorApplication.status.in_(TutorApplicationStatus.OPEN), 0), else_=1)
        conversation_id = (
            select(Conversation.id)
            .where(Conversation.application_id == TutorApplication.id)
            .correlate(TutorApplication)
            .scalar_subquery()
        )
        statement = (
            self._with_profile(conversation_id)
            .where(*filters)
            .order_by(open_first, TutorApplication.created_at, TutorApplication.id)
            .offset(offset)
            .limit(query.pageSize)
        )
        return [
            (app, int(count or 0), conv_id)
            for app, count, conv_id in self.db.execute(statement)
        ], total

    def list_for_request(
        self, request_id: UUID, query: ApplicationQuery
    ) -> tuple[list[tuple[TutorApplication, int]], int]:
        rows, total = self.list_for_request_with_conversations(request_id, query)
        return [(app, count) for app, count, _ in rows], total

    def get_detail(self, request_id: UUID, application_id: UUID) -> tuple[TutorApplication, int]:
        statement = self._with_profile().where(
            TutorApplication.request_id == request_id, TutorApplication.id == application_id
        )
        application, count = self.db.execute(statement).one()
        return application, int(count or 0)

    def get_verified_university(self, tutor_id: UUID) -> str | None:
        return self.db.scalar(
            select(StudentVerification.university)
            .where(
                StudentVerification.tutor_id == tutor_id,
                StudentVerification.status == VerificationStatus.VERIFIED,
            )
            .order_by(StudentVerification.reviewed_at.desc(), StudentVerification.id.desc())
            .limit(1)
        )

    def count_completed_sessions(self, tutor_id: UUID) -> int:
        return int(
            self.db.scalar(
                select(func.count(ClassSession.id))
                .join(LearningRoadmap, LearningRoadmap.id == ClassSession.roadmap_id)
                .where(LearningRoadmap.tutor_id == tutor_id, ClassSession.status == "Completed")
            )
            or 0
        )

    def list_recent_reviews(self, tutor_id: UUID, limit: int) -> list[Review]:
        return list(
            self.db.scalars(
                select(Review)
                .where(Review.reviewee_id == tutor_id)
                .order_by(Review.created_at.desc(), Review.id.desc())
                .limit(limit)
            )
        )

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
    def _with_profile(extra_column=None):  # type: ignore[no-untyped-def]
        evidence_count = (
            select(func.count())
            .select_from(TutorProfileEvidence)
            .where(TutorProfileEvidence.profile_id == TutorApplication.profile_id)
            .correlate(TutorApplication)
            .scalar_subquery()
        )
        columns = (
            (TutorApplication, evidence_count, extra_column)
            if extra_column is not None
            else (TutorApplication, evidence_count)
        )
        return select(*columns).options(
            selectinload(TutorApplication.tutor).joinedload(Tutor.user),
            selectinload(TutorApplication.profile).selectinload(TutorProfile.subjects),
        )
