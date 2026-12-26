from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, joinedload

from app.db.models import ClassSession, RescheduleRequest
from app.repositories.session_summary import session_summary
from app.schemas.class_sessions import ClassSessionQuery
from app.schemas.session_summary import SessionSummary


class ClassSessionRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def summary_for_roadmap(self, roadmap_id: UUID) -> SessionSummary:
        return session_summary(self.db, ClassSession.roadmap_id == roadmap_id)

    def list_for_roadmap(
        self, roadmap_id: UUID, query: ClassSessionQuery
    ) -> tuple[list[ClassSession], int]:
        filters = [ClassSession.roadmap_id == roadmap_id]
        if query.status is not None:
            filters.append(ClassSession.status == query.status)
        total = int(
            self.db.scalar(select(func.count()).select_from(ClassSession).where(*filters)) or 0
        )
        offset = (query.page - 1) * query.pageSize
        if total == 0 or offset >= total:
            return [], total
        statement = (
            select(ClassSession)
            .options(joinedload(ClassSession.reschedule_requests))
            .where(*filters)
            .order_by(ClassSession.scheduled_start_at.desc(), ClassSession.id.desc())
            .offset(offset)
            .limit(query.pageSize)
            .execution_options(populate_existing=True)
        )
        return list(self.db.scalars(statement).unique()), total

    def get_roadmap_id(self, session_id: UUID) -> UUID | None:
        return self.db.scalar(select(ClassSession.roadmap_id).where(ClassSession.id == session_id))

    def lock(self, session_id: UUID) -> ClassSession | None:
        # Chỉ khóa bảng buổi học, không khóa phía nullable của LEFT JOIN với đề nghị.
        return self.db.scalar(
            select(ClassSession)
            .where(ClassSession.id == session_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

    @staticmethod
    def _overlapping(
        roadmap_id: UUID, start: datetime, end: datetime, exclude_id: UUID | None = None
    ):
        statement = select(ClassSession.scheduled_start_at, ClassSession.scheduled_end_at).where(
            ClassSession.roadmap_id == roadmap_id,
            ClassSession.status != "Cancelled",
            ClassSession.scheduled_start_at < end,
            ClassSession.scheduled_end_at > start,
        )
        if exclude_id is not None:
            statement = statement.where(ClassSession.id != exclude_id)
        return statement

    def has_overlap(
        self, roadmap_id: UUID, start: datetime, end: datetime, *, exclude_id: UUID | None = None
    ) -> bool:
        return (
            self.db.scalar(self._overlapping(roadmap_id, start, end, exclude_id).exists().select())
            is True
        )

    def occupied_windows(
        self, roadmap_id: UUID, start: datetime, end: datetime
    ) -> list[tuple[datetime, datetime]]:
        return [(a, b) for a, b in self.db.execute(self._overlapping(roadmap_id, start, end))]

    def add_many(self, sessions: list[ClassSession]) -> None:
        self.db.add_all(sessions)
        self.db.flush()

    def transition(
        self, session_id: UUID, before: str, after: str, now: datetime, **fields: object
    ) -> bool:
        result = self.db.execute(
            update(ClassSession)
            .where(ClassSession.id == session_id, ClassSession.status == before)
            .values(status=after, updated_at=now, **fields)
        )
        return result.rowcount > 0

    def cancel_scheduled_sessions(self, roadmap_id: UUID, now: datetime) -> list[UUID]:
        # Khóa các buổi Scheduled theo thứ tự định danh để tránh kẹt khóa khi kết thúc lộ trình.
        session_ids = list(
            self.db.scalars(
                select(ClassSession.id)
                .where(
                    ClassSession.roadmap_id == roadmap_id,
                    ClassSession.status == "Scheduled",
                )
                .order_by(ClassSession.id.asc())
                .with_for_update()
            )
        )
        if session_ids:
            self.db.execute(
                update(ClassSession)
                .where(ClassSession.id.in_(session_ids), ClassSession.status == "Scheduled")
                .values(status="Cancelled", updated_at=now)
            )
        return session_ids

    def get_request_session_id(self, request_id: UUID) -> UUID | None:
        return self.db.scalar(
            select(RescheduleRequest.session_id).where(RescheduleRequest.id == request_id)
        )

    def add_request(self, request: RescheduleRequest) -> None:
        self.db.add(request)
        self.db.flush()

    def respond(self, request_id: UUID, after: str, now: datetime) -> bool:
        result = self.db.execute(
            update(RescheduleRequest)
            .where(RescheduleRequest.id == request_id, RescheduleRequest.status == "Pending")
            .values(status=after, responded_at=now)
        )
        return result.rowcount > 0

    def commit(self) -> None:
        self.db.commit()
