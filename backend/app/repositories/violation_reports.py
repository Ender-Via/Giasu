from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.constants import SanctionType, ViolationReportStatus
from app.db.models import (
    AccountSanction,
    Conversation,
    Message,
    TutorApplication,
    TutorRequest,
    User,
    ViolationEvidence,
    ViolationReport,
)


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
        statement = select(ViolationReport).where(
            ViolationReport.id == report_id,
            ViolationReport.reporter_id == reporter_id,
        )
        if for_update:
            statement = statement.with_for_update().execution_options(populate_existing=True)
        else:
            statement = statement.options(
                joinedload(ViolationReport.reported_user),
                selectinload(ViolationReport.evidences),
            )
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
        offset = (page - 1) * page_size
        if total == 0 or offset >= total:
            return [], total
        statement = (
            select(ViolationReport)
            .where(ViolationReport.reporter_id == reporter_id)
            .options(joinedload(ViolationReport.reported_user))
            .order_by(ViolationReport.created_at.desc(), ViolationReport.id.desc())
            .offset(offset)
            .limit(page_size)
        )
        return list(self.db.scalars(statement)), total

    def list_for_admin(
        self,
        *,
        status: str,
        category: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[ViolationReport], int]:
        filters = [ViolationReport.status == status]
        if category is not None:
            filters.append(ViolationReport.category == category)

        total = int(
            self.db.scalar(select(func.count()).select_from(ViolationReport).where(*filters)) or 0
        )
        offset = (page - 1) * page_size
        if total == 0 or offset >= total:
            return [], total

        if status == ViolationReportStatus.SUBMITTED:
            order_by = (ViolationReport.created_at.asc(), ViolationReport.id.asc())
        else:
            order_by = (ViolationReport.updated_at.desc(), ViolationReport.id.desc())

        statement = (
            select(ViolationReport)
            .where(*filters)
            .options(
                joinedload(ViolationReport.reporter),
                joinedload(ViolationReport.reported_user),
            )
            .order_by(*order_by)
            .offset(offset)
            .limit(page_size)
        )
        return list(self.db.scalars(statement)), total

    def get_for_admin(self, report_id: UUID) -> ViolationReport | None:
        statement = (
            select(ViolationReport)
            .where(ViolationReport.id == report_id)
            .options(
                joinedload(ViolationReport.reporter).joinedload(User.tutor),
                joinedload(ViolationReport.reporter).joinedload(User.parent),
                joinedload(ViolationReport.reported_user).joinedload(User.tutor),
                joinedload(ViolationReport.reported_user).joinedload(User.parent),
                joinedload(ViolationReport.handler),
                joinedload(ViolationReport.application)
                .joinedload(TutorApplication.request)
                .joinedload(TutorRequest.subject),
                selectinload(ViolationReport.evidences),
            )
        )
        return self.db.scalar(statement)

    def lock_for_admin_action(self, report_id: UUID) -> ViolationReport | None:
        statement = (
            select(ViolationReport)
            .where(ViolationReport.id == report_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return self.db.scalar(statement)

    def lock_user(self, user_id: UUID) -> User | None:
        statement = (
            select(User)
            .where(User.id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return self.db.scalar(statement)

    def get_user(self, user_id: UUID) -> User | None:
        return self.db.get(User, user_id)

    def count_resolved_since(
        self,
        reported_user_id: UUID,
        since_utc: datetime,
        *,
        exclude_report_id: UUID | None = None,
    ) -> int:
        filters = [
            ViolationReport.reported_user_id == reported_user_id,
            ViolationReport.status == ViolationReportStatus.RESOLVED,
            ViolationReport.resolved_at.is_not(None),
            ViolationReport.resolved_at >= since_utc,
        ]
        if exclude_report_id is not None:
            filters.append(ViolationReport.id != exclude_report_id)
        statement = select(func.count()).select_from(ViolationReport).where(*filters)
        return int(self.db.scalar(statement) or 0)

    def list_other_reports_for_user(
        self, reported_user_id: UUID, exclude_report_id: UUID
    ) -> list[ViolationReport]:
        statement = (
            select(ViolationReport)
            .where(
                ViolationReport.reported_user_id == reported_user_id,
                ViolationReport.id != exclude_report_id,
            )
            .order_by(ViolationReport.created_at.desc(), ViolationReport.id.desc())
        )
        return list(self.db.scalars(statement))

    def list_sanctions_for_user(self, user_id: UUID) -> list[AccountSanction]:
        statement = (
            select(AccountSanction)
            .where(AccountSanction.user_id == user_id)
            .options(joinedload(AccountSanction.creator))
            .order_by(AccountSanction.created_at.desc(), AccountSanction.id.desc())
        )
        return list(self.db.scalars(statement))

    def get_active_feature_lock(
        self, user_id: UUID, now: datetime
    ) -> AccountSanction | None:
        statement = (
            select(AccountSanction)
            .where(
                AccountSanction.user_id == user_id,
                AccountSanction.type == SanctionType.FEATURE_LOCK,
                AccountSanction.locked_until.is_not(None),
                AccountSanction.locked_until > now,
            )
            .order_by(AccountSanction.locked_until.desc(), AccountSanction.id.desc())
            .limit(1)
        )
        return self.db.scalar(statement)

    def list_messages_for_report(
        self,
        report_id: UUID,
        *,
        before: datetime | None,
        before_id: UUID | None,
        limit: int,
    ) -> tuple[bool, list[tuple[Message, str]], bool]:
        application_id = self.db.scalar(
            select(ViolationReport.application_id).where(ViolationReport.id == report_id)
        )
        if application_id is None:
            return False, [], False

        conversation_id = self.db.scalar(
            select(Conversation.id).where(Conversation.application_id == application_id)
        )
        if conversation_id is None:
            return True, [], False

        filters = [Message.conversation_id == conversation_id]
        if before is not None:
            filters.append(
                or_(
                    Message.sent_at < before,
                    and_(Message.sent_at == before, Message.id < before_id),
                )
                if before_id is not None
                else Message.sent_at < before
            )

        rows = list(
            self.db.execute(
                select(Message, User.full_name)
                .join(User, Message.sender_id == User.id)
                .where(*filters)
                .order_by(Message.sent_at.desc(), Message.id.desc())
                .limit(limit + 1)
            )
        )
        has_more = len(rows) > limit
        items = [(message, sender_name) for message, sender_name in rows[:limit]]
        items.reverse()
        return True, items, has_more

    def add(self, entity: object) -> None:
        self.db.add(entity)

    def flush(self) -> None:
        self.db.flush()

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()
