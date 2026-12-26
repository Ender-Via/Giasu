from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.db.models import (
    Conversation,
    Message,
    Student,
    Subject,
    Tutor,
    TutorApplication,
    TutorRequest,
    User,
)


@dataclass(frozen=True)
class ConversationSummaryRow:
    conversation: Conversation
    application_status: str
    tutor_id: UUID
    tutor_name: str
    parent_id: UUID
    parent_name: str
    subject_name: str
    education_level: str
    student_grade_level: int
    last_message: Message | None
    tutor_avatar_ref: str | None


class ConversationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_application_for_participant(
        self, application_id: UUID, user_id: UUID, *, for_update: bool = False
    ) -> TutorApplication | None:
        statement = (
            select(TutorApplication)
            .join(TutorRequest, TutorApplication.request_id == TutorRequest.id)
            .where(
                TutorApplication.id == application_id,
                or_(
                    TutorApplication.tutor_id == user_id,
                    TutorRequest.parent_id == user_id,
                ),
            )
        )
        if for_update:
            statement = statement.with_for_update(of=TutorApplication)
        return self.db.scalar(statement)

    def get_by_application_id(self, application_id: UUID) -> Conversation | None:
        statement = select(Conversation).where(Conversation.application_id == application_id)
        return self.db.scalar(statement)

    def get_ids_by_application_ids(
        self, application_ids: list[UUID]
    ) -> dict[UUID, UUID]:
        """Ánh xạ applicationId -> conversationId để gắn vào API phiếu ứng tuyển."""
        if not application_ids:
            return {}
        rows = self.db.execute(
            select(Conversation.application_id, Conversation.id).where(
                Conversation.application_id.in_(application_ids)
            )
        ).all()
        return {application_id: conversation_id for application_id, conversation_id in rows}

    def get_participant_application_status(
        self, conversation_id: UUID, user_id: UUID, *, for_update: bool = False
    ) -> str | None:
        statement = (
            select(TutorApplication.status)
            .join(Conversation, Conversation.application_id == TutorApplication.id)
            .join(TutorRequest, TutorApplication.request_id == TutorRequest.id)
            .where(
                Conversation.id == conversation_id,
                or_(
                    TutorApplication.tutor_id == user_id,
                    TutorRequest.parent_id == user_id,
                ),
            )
        )
        if for_update:
            statement = statement.with_for_update(of=TutorApplication)
        return self.db.scalar(statement)

    def get_summary_for_participant(
        self, conversation_id: UUID, user_id: UUID
    ) -> ConversationSummaryRow | None:
        tutor_user = aliased(User)
        parent_user = aliased(User)
        statement = (
            select(
                Conversation,
                TutorApplication.status,
                TutorApplication.tutor_id,
                tutor_user.full_name,
                TutorRequest.parent_id,
                parent_user.full_name,
                Subject.name,
                TutorRequest.education_level,
                Student.grade_level,
                Tutor.avatar_file_ref,
            )
            .join(TutorApplication, Conversation.application_id == TutorApplication.id)
            .join(TutorRequest, TutorApplication.request_id == TutorRequest.id)
            .join(Subject, TutorRequest.subject_id == Subject.id)
            .join(Student, TutorRequest.student_id == Student.id)
            .join(Tutor, TutorApplication.tutor_id == Tutor.user_id)
            .join(tutor_user, TutorApplication.tutor_id == tutor_user.id)
            .join(parent_user, TutorRequest.parent_id == parent_user.id)
            .where(
                Conversation.id == conversation_id,
                or_(
                    TutorApplication.tutor_id == user_id,
                    TutorRequest.parent_id == user_id,
                ),
            )
        )
        row = self.db.execute(statement).first()
        if row is None:
            return None
        last_messages = self._load_last_messages([row[0].id])
        return ConversationSummaryRow(
            conversation=row[0],
            application_status=row[1],
            tutor_id=row[2],
            tutor_name=row[3],
            parent_id=row[4],
            parent_name=row[5],
            subject_name=row[6],
            education_level=row[7],
            student_grade_level=row[8],
            last_message=last_messages.get(row[0].id),
            tutor_avatar_ref=row[9],
        )

    def list_mine(
        self, user_id: UUID, *, page: int, page_size: int
    ) -> tuple[list[ConversationSummaryRow], int]:
        participant_filter = or_(
            TutorApplication.tutor_id == user_id,
            TutorRequest.parent_id == user_id,
        )
        total = int(
            self.db.scalar(
                select(func.count())
                .select_from(Conversation)
                .join(TutorApplication, Conversation.application_id == TutorApplication.id)
                .join(TutorRequest, TutorApplication.request_id == TutorRequest.id)
                .where(participant_filter)
            )
            or 0
        )
        offset = (page - 1) * page_size
        if total == 0 or offset >= total:
            return [], total

        last_sent_subquery = (
            select(func.max(Message.sent_at))
            .where(Message.conversation_id == Conversation.id)
            .correlate(Conversation)
            .scalar_subquery()
        )
        tutor_user = aliased(User)
        parent_user = aliased(User)
        statement = (
            select(
                Conversation,
                TutorApplication.status,
                TutorApplication.tutor_id,
                tutor_user.full_name,
                TutorRequest.parent_id,
                parent_user.full_name,
                Subject.name,
                TutorRequest.education_level,
                Student.grade_level,
                Tutor.avatar_file_ref,
            )
            .join(TutorApplication, Conversation.application_id == TutorApplication.id)
            .join(TutorRequest, TutorApplication.request_id == TutorRequest.id)
            .join(Subject, TutorRequest.subject_id == Subject.id)
            .join(Student, TutorRequest.student_id == Student.id)
            .join(Tutor, TutorApplication.tutor_id == Tutor.user_id)
            .join(tutor_user, TutorApplication.tutor_id == tutor_user.id)
            .join(parent_user, TutorRequest.parent_id == parent_user.id)
            .where(participant_filter)
            .order_by(
                func.coalesce(last_sent_subquery, Conversation.created_at).desc(),
                Conversation.id.desc(),
            )
            .offset(offset)
            .limit(page_size)
        )
        rows = self.db.execute(statement).all()
        last_messages = self._load_last_messages([row[0].id for row in rows])
        items = [
            ConversationSummaryRow(
                conversation=row[0],
                application_status=row[1],
                tutor_id=row[2],
                tutor_name=row[3],
                parent_id=row[4],
                parent_name=row[5],
                subject_name=row[6],
                education_level=row[7],
                student_grade_level=row[8],
                last_message=last_messages.get(row[0].id),
                tutor_avatar_ref=row[9],
            )
            for row in rows
        ]
        return items, total

    def list_messages(
        self,
        conversation_id: UUID,
        *,
        after: datetime | None,
        after_id: UUID | None = None,
        before: datetime | None,
        before_id: UUID | None = None,
        limit: int,
    ) -> tuple[list[Message], bool]:
        if after is not None:
            after_filter = (
                or_(
                    Message.sent_at > after,
                    and_(Message.sent_at == after, Message.id > after_id),
                )
                if after_id is not None
                else Message.sent_at > after
            )
            rows = list(
                self.db.scalars(
                    select(Message)
                    .where(
                        Message.conversation_id == conversation_id,
                        after_filter,
                    )
                    .order_by(Message.sent_at.asc(), Message.id.asc())
                    .limit(limit + 1)
                )
            )
            has_more = len(rows) > limit
            return rows[:limit], has_more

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
            self.db.scalars(
                select(Message)
                .where(*filters)
                .order_by(Message.sent_at.desc(), Message.id.desc())
                .limit(limit + 1)
            )
        )
        has_more = len(rows) > limit
        items = rows[:limit]
        items.reverse()
        return items, has_more

    def _load_last_messages(self, conversation_ids: list[UUID]) -> dict[UUID, Message]:
        if not conversation_ids:
            return {}
        ranked = (
            select(
                Message.id.label("message_id"),
                func.row_number()
                .over(
                    partition_by=Message.conversation_id,
                    order_by=(Message.sent_at.desc(), Message.id.desc()),
                )
                .label("row_num"),
            )
            .where(Message.conversation_id.in_(conversation_ids))
            .subquery()
        )
        messages = self.db.scalars(
            select(Message)
            .join(ranked, Message.id == ranked.c.message_id)
            .where(ranked.c.row_num == 1)
        )
        return {msg.conversation_id: msg for msg in messages}

    def begin_nested(self):  # type: ignore[no-untyped-def]
        return self.db.begin_nested()

    def add(self, entity: object) -> None:
        self.db.add(entity)

    def flush(self) -> None:
        self.db.flush()

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()
