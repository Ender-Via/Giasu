from datetime import date, datetime
from itertools import pairwise
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    BeforeValidator,
    Field,
    StrictBool,
    StrictInt,
    ValidationError,
    ValidationInfo,
    ValidatorFunctionWrapHandler,
    field_validator,
    model_validator,
)

from app.schemas.recruitment import clean_text
from app.schemas.reviews import ReputationSummary
from app.schemas.tutor_search import PageQuery

RoadmapStatus = Literal["Draft", "PendingParent", "Active", "Ended"]
ClockTime = Annotated[str, Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")]

FIELD_MESSAGES = {
    "goal": "Mục tiêu (goal) phải từ 10 đến 1000 ký tự.",
    "scheduleSlots": "Lịch học (scheduleSlots) phải có từ 1 đến 7 khung.",
    "dayOfWeek": "Thứ (dayOfWeek) phải là số nguyên từ 1 đến 7.",
    "startTime": "Giờ bắt đầu (startTime) phải theo định dạng HH:mm.",
    "endTime": "Giờ kết thúc (endTime) phải theo định dạng HH:mm.",
    "scheduleNote": "Ghi chú lịch (scheduleNote) tối đa 500 ký tự.",
    "feePerSession": "Học phí (feePerSession) từ 50.000 đến 2.000.000 đồng, bội số của 1.000.",
    "startDate": "Ngày bắt đầu (startDate) phải theo định dạng yyyy-MM-dd.",
    "endDate": "Ngày kết thúc (endDate) phải theo định dạng yyyy-MM-dd.",
    "planItems": "Kế hoạch tuần (planItems) phải có từ 1 đến 52 mục.",
    "weekNumber": "Số tuần (weekNumber) phải là số nguyên từ 1 đến 52.",
    "plannedContent": "Nội dung tuần (plannedContent) phải từ 1 đến 1000 ký tự.",
    "plannedSessions": "Số buổi (plannedSessions) phải là số nguyên từ 1 đến 7.",
    "feedback": "Góp ý (feedback) phải từ 1 đến 1000 ký tự.",
    "isDone": "Trạng thái hoàn thành (isDone) phải là true hoặc false.",
}


def parse_date(value: object) -> date:
    if isinstance(value, str):
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value:
            return parsed
    elif type(value) is date:
        return value
    raise ValueError("Ngày phải theo định dạng yyyy-MM-dd.")


class RoadmapInput(BaseModel):
    @field_validator("*", mode="wrap")
    @classmethod
    def explain_error(
        cls, value: object, handler: ValidatorFunctionWrapHandler, info: ValidationInfo
    ) -> object:
        try:
            return handler(value)
        except ValidationError as error:
            message = FIELD_MESSAGES.get(info.field_name)
            # Giữ thông tin chi tiết cho lỗi bên trong một khung lịch hoặc mục kế hoạch.
            if message and all(not item["loc"] for item in error.errors(include_url=False)):
                raise ValueError(message) from error
            raise


class ScheduleSlot(RoadmapInput):
    dayOfWeek: Annotated[StrictInt, Field(ge=1, le=7)]
    startTime: ClockTime
    endTime: ClockTime

    @model_validator(mode="after")
    def check_time_order(self) -> "ScheduleSlot":
        if self.endTime <= self.startTime:
            raise ValueError("Giờ kết thúc (endTime) phải sau giờ bắt đầu (startTime).")
        return self


class PlanItemInput(RoadmapInput):
    weekNumber: Annotated[StrictInt, Field(ge=1, le=52)]
    plannedContent: Annotated[
        str, BeforeValidator(clean_text), Field(min_length=1, max_length=1000)
    ]
    plannedSessions: Annotated[StrictInt, Field(ge=1, le=7)]


class RoadmapWriteRequest(RoadmapInput):
    goal: Annotated[str, BeforeValidator(clean_text), Field(min_length=10, max_length=1000)]
    scheduleSlots: Annotated[list[ScheduleSlot], Field(min_length=1, max_length=7)]
    scheduleNote: Annotated[str, Field(max_length=500)] | None = None
    feePerSession: Annotated[StrictInt, Field(ge=50_000, le=2_000_000, multiple_of=1000)]
    startDate: Annotated[date, BeforeValidator(parse_date)]
    endDate: Annotated[date, BeforeValidator(parse_date)] | None = None
    planItems: Annotated[list[PlanItemInput], Field(min_length=1, max_length=52)]

    @field_validator("scheduleNote", mode="before")
    @classmethod
    def clean_note(cls, value: object) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str) or "\x00" in value:
            raise ValueError(FIELD_MESSAGES["scheduleNote"])
        return clean_text(value)

    @field_validator("scheduleSlots")
    @classmethod
    def check_overlap(cls, slots: list[ScheduleSlot]) -> list[ScheduleSlot]:
        ordered = sorted(slots, key=lambda slot: (slot.dayOfWeek, slot.startTime))
        for previous, current in pairwise(ordered):
            if previous.dayOfWeek == current.dayOfWeek and previous.endTime > current.startTime:
                raise ValueError("Các khung lịch (scheduleSlots) cùng ngày không được chồng nhau.")
        return ordered

    @field_validator("planItems")
    @classmethod
    def check_unique_weeks(cls, items: list[PlanItemInput]) -> list[PlanItemInput]:
        if len({item.weekNumber for item in items}) != len(items):
            raise ValueError("Số tuần (weekNumber) trong kế hoạch không được trùng.")
        return items

    @model_validator(mode="after")
    def check_dates(self) -> "RoadmapWriteRequest":
        if self.endDate is not None and self.endDate < self.startDate:
            raise ValueError("Ngày kết thúc (endDate) phải từ ngày bắt đầu trở đi.")
        return self


class CreateRoadmapRequest(RoadmapWriteRequest):
    applicationId: UUID


class RoadmapFeedback(RoadmapInput):
    feedback: Annotated[str, BeforeValidator(clean_text), Field(min_length=1, max_length=1000)]


class PlanCompletion(RoadmapInput):
    isDone: StrictBool


class RoadmapQuery(PageQuery):
    status: RoadmapStatus | None = None

    @field_validator("status", mode="before")
    @classmethod
    def allow_empty_status(cls, value: object) -> object:
        return None if value == "" else value


class RoadmapResult(BaseModel):
    id: UUID
    status: RoadmapStatus


class RoadmapEndResult(RoadmapResult):
    endedAtUtc: datetime


class RoadmapCounterpart(BaseModel):
    fullName: str
    avatarUrl: str | None = None


class RoadmapContact(RoadmapCounterpart):
    phone: str
    reputation: ReputationSummary


class RoadmapListItem(RoadmapResult):
    applicationId: UUID
    studentName: str | None
    studentGradeLevel: int
    subjectName: str
    counterpart: RoadmapCounterpart
    startDate: date
    feePerSession: int
    updatedAtUtc: datetime


class RoadmapPage(PageQuery):
    items: list[RoadmapListItem]
    totalCount: int


class PlanItem(PlanItemInput):
    id: UUID
    isDone: bool


class RoadmapRelation(BaseModel):
    subjectName: str
    educationLevel: str
    sessionsPerWeek: int
    teachingMode: str
    province: str | None
    ward: str | None
    address: str | None
    requirements: str
    studentName: str | None
    studentGradeLevel: int
    counterpart: RoadmapContact


class RoadmapDetail(RoadmapResult):
    applicationId: UUID
    goal: str
    scheduleSlots: list[ScheduleSlot]
    scheduleNote: str | None
    feePerSession: int
    startDate: date
    endDate: date | None
    planItems: list[PlanItem]
    parentFeedback: str | None
    relation: RoadmapRelation
    createdAtUtc: datetime
    updatedAtUtc: datetime
    submittedAtUtc: datetime | None
    approvedAtUtc: datetime | None
    endedAtUtc: datetime | None = None
