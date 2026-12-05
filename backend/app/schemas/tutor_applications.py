from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, field_validator

from app.core.recruitment_status import TutorApplicationStatusName
from app.schemas.recruitment import TutorRequestSummary, clean_text
from app.schemas.tutor_search import PageQuery


class ApplyRequest(BaseModel):
    requestId: UUID
    profileId: UUID
    introduction: str

    @field_validator("introduction", mode="before")
    @classmethod
    def check_introduction(cls, value: object) -> str:
        introduction = clean_text(value)
        if introduction is None or not 20 <= len(introduction) <= 1000:
            raise ValueError("Lời giới thiệu phải từ 20 đến 1000 ký tự.")
        return introduction


class ApplicationQuery(PageQuery):
    status: TutorApplicationStatusName | None = None

    @field_validator("status", mode="before")
    @classmethod
    def allow_empty_status(cls, value: object) -> object:
        return None if value == "" else value


class ApplicationResult(BaseModel):
    id: UUID
    status: TutorApplicationStatusName


class ApplicationItem(ApplicationResult):
    requestId: UUID
    profileId: UUID
    profileTitle: str
    request: TutorRequestSummary
    requestAvailable: bool
    trialScheduledAtUtc: datetime | None
    trialNote: str | None
    decisionReason: str | None = None
    conversationId: UUID | None = None
    createdAtUtc: datetime
    updatedAtUtc: datetime


class ApplicationDetail(ApplicationItem):
    introduction: str


class ApplicationListItem(ApplicationItem):
    roadmapId: UUID | None = None


class ApplicationPage(PageQuery):
    items: list[ApplicationListItem]
    totalCount: int
    openCount: int
