from datetime import datetime
from typing import Final, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.clock import as_utc
from app.core.recruitment_status import TutorApplicationStatusName

MESSAGE_MAX_LEN: Final = 2000
MSG_INVALID_CONTENT: Final = "Nội dung tin nhắn phải từ 1 đến 2000 ký tự."
MSG_INVALID_CURSOR_PAIR: Final = "Không thể dùng đồng thời cả after và before."
MSG_INVALID_CURSOR_ID: Final = "afterId/beforeId phải đi kèm after/before tương ứng."


class OpenConversationRequest(BaseModel):
    applicationId: UUID


class OpenConversationResponse(BaseModel):
    id: UUID
    applicationId: UUID


class ConversationCounterpartResponse(BaseModel):
    fullName: str
    role: Literal["Tutor", "Parent"]
    avatarUrl: str | None = None


class ConversationRequestSummaryResponse(BaseModel):
    subjectName: str
    educationLevel: str
    studentGradeLevel: int


class LastMessageResponse(BaseModel):
    content: str
    sentAtUtc: datetime
    isMine: bool


class ConversationItemResponse(BaseModel):
    id: UUID
    applicationId: UUID
    applicationStatus: TutorApplicationStatusName
    canSend: bool
    counterpart: ConversationCounterpartResponse
    request: ConversationRequestSummaryResponse
    lastMessage: LastMessageResponse | None


class ConversationPageResponse(BaseModel):
    items: list[ConversationItemResponse]
    page: int
    pageSize: int
    totalCount: int


class SendMessageRequest(BaseModel):
    content: str

    @field_validator("content", mode="before")
    @classmethod
    def check_content(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError(MSG_INVALID_CONTENT)
        cleaned = value.strip()
        if not 1 <= len(cleaned) <= MESSAGE_MAX_LEN:
            raise ValueError(MSG_INVALID_CONTENT)
        return cleaned


class MessageItemResponse(BaseModel):
    id: UUID
    content: str
    sentAtUtc: datetime
    isMine: bool


class MessageListResponse(BaseModel):
    items: list[MessageItemResponse]
    hasMore: bool


class MessagesQuery(BaseModel):
    after: datetime | None = None
    afterId: UUID | None = None
    before: datetime | None = None
    beforeId: UUID | None = None
    limit: int = Field(default=50, ge=1, le=100)

    @field_validator("after", "before", mode="after")
    @classmethod
    def normalize_utc(cls, value: datetime | None) -> datetime | None:
        return as_utc(value) if value is not None else None

    @model_validator(mode="after")
    def validate_cursor_pair(self) -> "MessagesQuery":
        if self.after is not None and self.before is not None:
            raise ValueError(MSG_INVALID_CURSOR_PAIR)
        if (self.afterId is not None and self.after is None) or (
            self.beforeId is not None and self.before is None
        ):
            raise ValueError(MSG_INVALID_CURSOR_ID)
        return self
