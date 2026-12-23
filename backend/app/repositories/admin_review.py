from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.constants import TutorProfileStatus
from app.core.recruitment_status import TutorApplicationStatus, TutorRequestStatus
from app.db.models import (
    Parent,
    Tutor,
    TutorApplication,
    TutorProfile,
    TutorProfileEvidence,
    TutorRequest,
)


class AdminReviewRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_tutor_profiles(
        self, *, status: str, page: int, page_size: int
    ) -> tuple[list[TutorProfile], int]:
        rows, total = self.list_tutor_profiles_with_counts(
            status=status, page=page, page_size=page_size
        )
        return [profile for profile, _ in rows], total

    def list_tutor_profiles_with_counts(
        self, *, status: str, page: int, page_size: int
    ) -> tuple[list[tuple[TutorProfile, int]], int]:
        filters = [TutorProfile.status == status]
        total = int(
            self.db.scalar(select(func.count()).select_from(TutorProfile).where(*filters)) or 0
        )
        offset = (page - 1) * page_size
        if total == 0 or offset >= total:
            return [], total
        if status == TutorProfileStatus.PENDING_REVIEW:
            ordering = (
                TutorProfile.submitted_at.asc(),
                TutorProfile.created_at.asc(),
                TutorProfile.id.asc(),
            )
        else:
            ordering = (TutorProfile.reviewed_at.desc(), TutorProfile.id.desc())

        evidence_count = (
            select(func.count())
            .select_from(TutorProfileEvidence)
            .where(TutorProfileEvidence.profile_id == TutorProfile.id)
            .correlate(TutorProfile)
            .scalar_subquery()
        )
        statement = (
            select(TutorProfile, evidence_count)
            .where(*filters)
            .options(
                selectinload(TutorProfile.subjects),
                joinedload(TutorProfile.tutor).joinedload(Tutor.user),
                joinedload(TutorProfile.reviewer),
            )
            .order_by(*ordering)
            .offset(offset)
            .limit(page_size)
        )
        return [(profile, int(count or 0)) for profile, count in self.db.execute(statement)], total

    def get_tutor_profile(
        self, profile_id: UUID, *, populate_existing: bool = False
    ) -> TutorProfile | None:
        statement = (
            select(TutorProfile)
            .where(TutorProfile.id == profile_id)
            .options(
                selectinload(TutorProfile.subjects),
                selectinload(TutorProfile.evidences),
                joinedload(TutorProfile.tutor).joinedload(Tutor.user),
                joinedload(TutorProfile.reviewer),
            )
        )
        if populate_existing:
            statement = statement.execution_options(populate_existing=True)
        return self.db.scalar(statement)

    def transition_tutor_profile(
        self,
        profile_id: UUID,
        *,
        to_status: str,
        reviewed_by: UUID,
        reviewed_at: datetime,
        reject_reason: str | None = None,
    ) -> bool:
        result = self.db.execute(
            update(TutorProfile)
            .where(
                TutorProfile.id == profile_id,
                TutorProfile.status == TutorProfileStatus.PENDING_REVIEW,
            )
            .values(
                status=to_status,
                reject_reason=reject_reason,
                reviewed_by=reviewed_by,
                reviewed_at=reviewed_at,
                updated_at=reviewed_at,
            )
        )
        return result.rowcount > 0

    def list_tutor_requests(
        self, *, status: str, page: int, page_size: int
    ) -> tuple[list[tuple[TutorRequest, int]], int]:
        filters = [TutorRequest.status == status]
        total = int(
            self.db.scalar(select(func.count()).select_from(TutorRequest).where(*filters)) or 0
        )
        offset = (page - 1) * page_size
        if total == 0 or offset >= total:
            return [], total
        open_count = (
            select(func.count())
            .select_from(TutorApplication)
            .where(
                TutorApplication.request_id == TutorRequest.id,
                TutorApplication.status.in_(TutorApplicationStatus.OPEN),
            )
            .correlate(TutorRequest)
            .scalar_subquery()
        )
        if status == TutorRequestStatus.PENDING_REVIEW:
            ordering = (TutorRequest.submitted_at.asc(), TutorRequest.id.asc())
        else:
            ordering = (
                TutorRequest.reviewed_at.desc(),
                TutorRequest.updated_at.desc(),
                TutorRequest.id.desc(),
            )

        statement = (
            select(TutorRequest, open_count)
            .where(*filters)
            .options(
                selectinload(TutorRequest.student),
                selectinload(TutorRequest.subject),
                joinedload(TutorRequest.parent).joinedload(Parent.user),
                joinedload(TutorRequest.reviewer),
            )
            .order_by(*ordering)
            .offset(offset)
            .limit(page_size)
        )
        return [(request, int(count or 0)) for request, count in self.db.execute(statement)], total

    def get_tutor_request(
        self, request_id: UUID, *, populate_existing: bool = False
    ) -> TutorRequest | None:
        statement = (
            select(TutorRequest)
            .where(TutorRequest.id == request_id)
            .options(
                selectinload(TutorRequest.student),
                selectinload(TutorRequest.subject),
                joinedload(TutorRequest.parent).joinedload(Parent.user),
                joinedload(TutorRequest.reviewer),
            )
        )
        if populate_existing:
            statement = statement.execution_options(populate_existing=True)
        return self.db.scalar(statement)

    def count_open_applications(self, request_id: UUID) -> int:
        statement = (
            select(func.count())
            .select_from(TutorApplication)
            .where(
                TutorApplication.request_id == request_id,
                TutorApplication.status.in_(TutorApplicationStatus.OPEN),
            )
        )
        return int(self.db.scalar(statement) or 0)

    def transition_tutor_request(
        self,
        request_id: UUID,
        *,
        to_status: str,
        reviewed_by: UUID,
        reviewed_at: datetime,
        expires_at: datetime | None,
        reject_reason: str | None = None,
        expected_updated_at: datetime | None = None,
    ) -> bool:
        filters = [
            TutorRequest.id == request_id,
            TutorRequest.status == TutorRequestStatus.PENDING_REVIEW,
        ]
        if expected_updated_at is not None:
            filters.append(TutorRequest.updated_at == expected_updated_at)
        result = self.db.execute(
            update(TutorRequest)
            .where(*filters)
            .values(
                status=to_status,
                reject_reason=reject_reason,
                reviewed_by=reviewed_by,
                reviewed_at=reviewed_at,
                expires_at=expires_at,
                expiry_reminded_at=None,
                updated_at=reviewed_at,
            )
        )
        return result.rowcount > 0

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()
