from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.constants import ViolationReportStatus
from app.db.models import TutorApplication, TutorRequest, ViolationEvidence, ViolationReport


class ViolationReportRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_application_with_parties(
        self, application_id: UUID, user_id: UUID
    ) -> tuple[TutorApplication, UUID] | None:
        """Lấy phiếu ứng tuyển nếu người gọi là gia sư của phiếu hoặc phụ huynh chủ tin."""
        statement = (
            select(TutorApplication, TutorRequest.parent_id)
            .join(TutorRequest, TutorApplication.request_id == TutorRequest.id)
            .where(
                TutorApplication.id == application_id,
                or_(
                    TutorApplication.tutor_id == user_id,
                    TutorRequest.parent_id == user_id,
                ),
            )
        )
        row = self.db.execute(statement).first()
        if row is None:
            return None
        return row[0], row[1]

    def has_active_report(self, reporter_id: UUID, application_id: UUID) -> bool:
        statement = (
            select(ViolationReport.id)
            .where(
                ViolationReport.reporter_id == reporter_id,
                ViolationReport.application_id == application_id,
                ViolationReport.status.in_(ViolationReportStatus.ACTIVE),
            )
            .limit(1)
        )
        return self.db.scalar(statement) is not None

    def get_for_reporter(
        self, report_id: UUID, reporter_id: UUID, *, for_update: bool = False
    ) -> ViolationReport | None:
        statement = (
            select(ViolationReport)
            .where(
                ViolationReport.id == report_id,
                ViolationReport.reporter_id == reporter_id,
            )
            .options(
                joinedload(ViolationReport.reported_user),
                selectinload(ViolationReport.evidences),
            )
        )
        if for_update:
            statement = statement.with_for_update().execution_options(populate_existing=True)
        return self.db.scalar(statement)

    def count_evidences(self, report_id: UUID) -> int:
        statement = (
            select(func.count())
            .select_from(ViolationEvidence)
            .where(ViolationEvidence.report_id == report_id)
        )
        return int(self.db.scalar(statement) or 0)

    def list_mine(
        self, reporter_id: UUID, *, page: int, page_size: int
    ) -> tuple[list[ViolationReport], int]:
        total = int(
            self.db.scalar(
                select(func.count())
                .select_from(ViolationReport)
                .where(ViolationReport.reporter_id == reporter_id)
            )
            or 0
        )
        statement = (
            select(ViolationReport)
            .where(ViolationReport.reporter_id == reporter_id)
            .options(joinedload(ViolationReport.reported_user))
            .order_by(ViolationReport.created_at.desc(), ViolationReport.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self.db.scalars(statement)), total

    def add(self, entity: object) -> None:
        self.db.add(entity)

    def flush(self) -> None:
        self.db.flush()

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()
