from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    Field,
    StrictInt,
    ValidationError,
    ValidationInfo,
    ValidatorFunctionWrapHandler,
    field_validator,
    model_validator,
)

from app.core.clock import VIETNAM_TIMEZONE, as_utc
from app.schemas.recruitment import clean_text
from app.schemas.session_summary import SessionSummary
from app.schemas.tutor_search import PageQuery

SessionStatus = Literal["Scheduled", "PendingConfirm", "Completed", "Disputed", "Cancelled"]
RescheduleStatus = Literal["Pending", "Accepted", "Rejected"]

FIELD_MESSAGES = {
    "scheduledStartAtUtc": "Giờ bắt đầu (scheduledStartAtUtc) phải có múi giờ.",
    "scheduledEndAtUtc": "Giờ kết thúc (scheduledEndAtUtc) phải có múi giờ.",
    "proposedStartAtUtc": "Giờ bắt đầu đề xuất (proposedStartAtUtc) phải có múi giờ.",
    "proposedEndAtUtc": "Giờ kết thúc đề xuất (proposedEndAtUtc) phải có múi giờ.",
    "taughtContent": "Nội dung đã dạy (taughtContent) phải từ 5 đến 2000 ký tự.",
    "homework": "Bài tập về nhà (homework) tối đa 1000 ký tự.",
    "understandingLevel": "Mức tiếp thu (understandingLevel) phải là số nguyên từ 1 đến 5.",
    "tutorNote": "Nhận xét (tutorNote) tối đa 1000 ký tự.",
    "reason": "Lý do (reason) phải từ 1 đến 500 ký tự.",
}


def parse_timestamp(value: object) -> datetime:
    if isinstance(value, str):
        return datetime.fromisoformat(value)
    if isinstance(value, datetime):
        return value
    raise ValueError("Thời điểm phải theo định dạng ISO 8601.")


Timestamp = Annotated[AwareDatetime, BeforeValidator(parse_timestamp)]


class SessionInput(BaseModel):
    @field_validator("*", mode="wrap")
    @classmethod
    def explain_error(
        cls, value: object, handler: ValidatorFunctionWrapHandler, info: ValidationInfo
    ) -> object:
        try:
            result = handler(value)
            if isinstance(result, datetime):
                result = as_utc(result)
                result.astimezone(VIETNAM_TIMEZONE)
            return result
        except (ValidationError, OverflowError) as error:
            raise ValueError(FIELD_MESSAGES[info.field_name]) from error


class ScheduleSession(SessionInput):
    scheduledStartAtUtc: Timestamp
    scheduledEndAtUtc: Timestamp

    @model_validator(mode="after")
    def check_time_order(self) -> "ScheduleSession":
        if self.scheduledEndAtUtc <= self.scheduledStartAtUtc:
            raise ValueError("Giờ kết thúc (scheduledEndAtUtc) phải sau giờ bắt đầu.")
        return self


class RecordSession(SessionInput):
    taughtContent: Annotated[str, BeforeValidator(clean_text), Field(min_length=5, max_length=2000)]
    homework: Annotated[str, BeforeValidator(clean_text), Field(max_length=1000)] | None = None
    understandingLevel: Annotated[StrictInt, Field(ge=1, le=5)]
    tutorNote: Annotated[str, BeforeValidator(clean_text), Field(max_length=1000)] | None = None

    @field_validator("homework", "tutorNote", mode="before")
    @classmethod
    def validate_optional_text(cls, value: object, info: ValidationInfo) -> object:
        if value is not None and (not isinstance(value, str) or "\x00" in value):
            raise ValueError(FIELD_MESSAGES[info.field_name])
        return value


class RecordDirectSession(ScheduleSession, RecordSession):
    pass


class SessionReason(SessionInput):
    reason: Annotated[str, BeforeValidator(clean_text), Field(min_length=1, max_length=500)]


class ProposeReschedule(SessionReason):
    proposedStartAtUtc: Timestamp
    proposedEndAtUtc: Timestamp

    @model_validator(mode="after")
    def check_time_order(self) -> "ProposeReschedule":
        if self.proposedEndAtUtc <= self.proposedStartAtUtc:
            raise ValueError("Giờ kết thúc đề xuất (proposedEndAtUtc) phải sau giờ bắt đầu.")
        return self


class ClassSessionQuery(PageQuery):
    status: SessionStatus | None = None

    @field_validator("status", mode="before")
    @classmethod
    def allow_empty_status(cls, value: object) -> object:
        return None if value == "" else value


class RescheduleItem(BaseModel):
    id: UUID
    requestedBy: UUID
    proposedStartAtUtc: datetime
    proposedEndAtUtc: datetime
    reason: str
    status: RescheduleStatus
    createdAtUtc: datetime
    respondedAtUtc: datetime | None
    canRespond: bool


class SessionResult(BaseModel):
    id: UUID
    status: SessionStatus


class ConfirmedSession(SessionResult):
    confirmedAtUtc: datetime


class DisputedSession(SessionResult):
    disputeReason: str


class SessionItem(SessionResult):
    roadmapId: UUID
    scheduledStartAtUtc: datetime
    scheduledEndAtUtc: datetime
    taughtContent: str | None
    homework: str | None
    understandingLevel: int | None
    tutorNote: str | None
    recordedAtUtc: datetime | None
    confirmedAtUtc: datetime | None
    disputeReason: str | None
    canRecord: bool
    canConfirm: bool
    canDispute: bool
    canCancel: bool
    myRescheduleCount: int
    rescheduleRequests: list[RescheduleItem]


class SessionPage(BaseModel):
    summary: SessionSummary
    items: list[SessionItem]
    page: int
    pageSize: int
    totalCount: int


class GeneratedSessions(BaseModel):
    createdCount: int


class RescheduleOutcome(BaseModel):
    outcome: Literal["Pending", "SessionCancelled"]
    sessionStatus: SessionStatus
    request: RescheduleItem | None


class RescheduleResult(BaseModel):
    id: UUID
    status: RescheduleStatus
    sessionStatus: SessionStatus


class RescheduleAccepted(RescheduleResult):
    scheduledStartAtUtc: datetime
    scheduledEndAtUtc: datetime
