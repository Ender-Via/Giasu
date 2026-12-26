from datetime import datetime
from typing import Literal, cast
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError

from app.core.clock import as_utc, utc_now
from app.core.constants import ROLE_PARENT, ROLE_TUTOR
from app.core.recruitment_status import TutorApplicationStatus, TutorApplicationStatusName
from app.db.models import Conversation, Message
from app.repositories.conversations import ConversationRepository, ConversationSummaryRow
from app.schemas.conversations import (
    ConversationCounterpartResponse,
    ConversationItemResponse,
    ConversationPageResponse,
    ConversationRequestSummaryResponse,
    LastMessageResponse,
    MessageItemResponse,
    MessageListResponse,
    OpenConversationResponse,
)
from app.services.errors import ConflictError, NotFoundError
from app.services.tutor_avatars import TutorAvatarUrls

MSG_APPLICATION_NOT_FOUND = "Không tìm thấy phiếu ứng tuyển."
MSG_CONVERSATION_NOT_FOUND = "Không tìm thấy hội thoại."
MSG_APPLICATION_PENDING = "Phụ huynh chưa xem phiếu này, chưa nhắn tin được."
MSG_APPLICATION_CLOSED_CANNOT_OPEN = "Phiếu đã kết thúc, không mở được hội thoại."
MSG_CONVERSATION_READONLY = "Hội thoại đã đóng vì phiếu ứng tuyển đã kết thúc."


def _to_summary_response(row: ConversationSummaryRow, user_id: UUID) -> ConversationItemResponse:
    if row.tutor_id == user_id:
        counterpart = ConversationCounterpartResponse(
            fullName=row.parent_name,
            role=cast(Literal["Tutor", "Parent"], ROLE_PARENT),
        )
    else:
        counterpart = ConversationCounterpartResponse(
            fullName=row.tutor_name,
            role=cast(Literal["Tutor", "Parent"], ROLE_TUTOR),
        )

    last_message = (
        LastMessageResponse(
            content=row.last_message.content,
            sentAtUtc=as_utc(row.last_message.sent_at),
            isMine=row.last_message.sender_id == user_id,
        )
        if row.last_message is not None
        else None
    )
    return ConversationItemResponse(
        id=row.conversation.id,
        applicationId=row.conversation.application_id,
        applicationStatus=cast(TutorApplicationStatusName, row.application_status),
        canSend=row.application_status in TutorApplicationStatus.CHAT_ALLOWED,
        counterpart=counterpart,
        request=ConversationRequestSummaryResponse(
            subjectName=row.subject_name,
            educationLevel=row.education_level,
            studentGradeLevel=row.student_grade_level,
        ),
        lastMessage=last_message,
    )


def _to_message_response(message: Message, user_id: UUID) -> MessageItemResponse:
    return MessageItemResponse(
        id=message.id,
        content=message.content,
        sentAtUtc=as_utc(message.sent_at),
        isMine=message.sender_id == user_id,
    )


class ConversationService:
    def __init__(
        self, conversations: ConversationRepository, avatars: TutorAvatarUrls | None = None
    ) -> None:
        self.conversations = conversations
        self.avatars = avatars

    def _to_summaries(
        self, rows: list[ConversationSummaryRow], user_id: UUID
    ) -> list[ConversationItemResponse]:
        items = [_to_summary_response(row, user_id) for row in rows]
        if self.avatars is not None:
            self.conversations.rollback()
            self.avatars.attach(
                (item.counterpart, row.tutor_avatar_ref)
                for item, row in zip(items, rows, strict=True)
                if item.counterpart.role == ROLE_TUTOR
            )
        return items

    def open_conversation(
        self, user_id: UUID, application_id: UUID
    ) -> tuple[OpenConversationResponse, bool]:
        application = self.conversations.get_application_for_participant(
            application_id, user_id, for_update=True
        )
        if application is None:
            raise NotFoundError(MSG_APPLICATION_NOT_FOUND)

        existing = self.conversations.get_by_application_id(application.id)
        if existing is not None:
            return OpenConversationResponse(
                id=existing.id, applicationId=existing.application_id
            ), False

        if application.status == TutorApplicationStatus.PENDING:
            raise ConflictError(MSG_APPLICATION_PENDING)
        if application.status not in TutorApplicationStatus.CHAT_ALLOWED:
            raise ConflictError(MSG_APPLICATION_CLOSED_CANNOT_OPEN)

        conversation = Conversation(
            id=uuid4(),
            application_id=application.id,
            created_at=utc_now(),
        )
        try:
            with self.conversations.begin_nested():
                self.conversations.add(conversation)
                self.conversations.flush()
            self.conversations.commit()
            return OpenConversationResponse(
                id=conversation.id, applicationId=conversation.application_id
            ), True
        except IntegrityError:
            self.conversations.rollback()
            concurrent = self.conversations.get_by_application_id(application.id)
            if concurrent is None:
                raise
            return OpenConversationResponse(
                id=concurrent.id, applicationId=concurrent.application_id
            ), False

    def list_mine(
        self, user_id: UUID, *, page: int, page_size: int
    ) -> ConversationPageResponse:
        rows, total_count = self.conversations.list_mine(
            user_id, page=page, page_size=page_size
        )
        return ConversationPageResponse(
            items=self._to_summaries(rows, user_id),
            page=page,
            pageSize=page_size,
            totalCount=total_count,
        )

    def get_detail(self, user_id: UUID, conversation_id: UUID) -> ConversationItemResponse:
        row = self.conversations.get_summary_for_participant(conversation_id, user_id)
        if row is None:
            raise NotFoundError(MSG_CONVERSATION_NOT_FOUND)
        return self._to_summaries([row], user_id)[0]

    def list_messages(
        self,
        user_id: UUID,
        conversation_id: UUID,
        *,
        after: datetime | None,
        after_id: UUID | None = None,
        before: datetime | None,
        before_id: UUID | None = None,
        limit: int,
    ) -> MessageListResponse:
        status = self.conversations.get_participant_application_status(conversation_id, user_id)
        if status is None:
            raise NotFoundError(MSG_CONVERSATION_NOT_FOUND)
        items, has_more = self.conversations.list_messages(
            conversation_id,
            after=after,
            after_id=after_id,
            before=before,
            before_id=before_id,
            limit=limit,
        )
        return MessageListResponse(
            items=[_to_message_response(item, user_id) for item in items],
            hasMore=has_more,
        )

    def send_message(
        self, user_id: UUID, conversation_id: UUID, content: str
    ) -> MessageItemResponse:
        app_status = self.conversations.get_participant_application_status(
            conversation_id, user_id, for_update=True
        )
        if app_status is None:
            raise NotFoundError(MSG_CONVERSATION_NOT_FOUND)
        if app_status not in TutorApplicationStatus.CHAT_ALLOWED:
            raise ConflictError(MSG_CONVERSATION_READONLY)

        message = Message(
            id=uuid4(),
            conversation_id=conversation_id,
            sender_id=user_id,
            content=content,
            sent_at=utc_now(),
        )
        self.conversations.add(message)
        self.conversations.commit()
        return _to_message_response(message, user_id)
