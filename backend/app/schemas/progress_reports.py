import unicodedata
from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from pydantic import (
    BaseModel,
    BeforeValidator,
    ValidationError,
    ValidationInfo,
    ValidatorFunctionWrapHandler,
    field_validator,
    model_validator,
)

from app.schemas.learning_roadmaps import parse_date
from app.schemas.session_summary import SessionSummary
from app.schemas.tutor_search import PageQuery

FIELD_MESSAGES = {
    "periodStart": "Ngày bắt đầu (periodStart) phải theo định dạng yyyy-MM-dd.",
    "periodEnd": "Ngày kết thúc (periodEnd) phải theo định dạng yyyy-MM-dd.",
}


def _parse_tutor_comment(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("Nhận xét (tutorComment) phải là chuỗi ký tự.")
    if "\x00" in value:
        raise ValueError("Nhận xét (tutorComment) chứa ký tự không hợp lệ.")
    cleaned = unicodedata.normalize("NFC", value).strip()
    if not cleaned:
        return None
    if len(cleaned) > 1000:
        raise ValueError("Nhận xét (tutorComment) tối đa 1000 ký tự.")
    return cleaned


class ProgressReportQuery(PageQuery):
    pass


class ReportPeriod(BaseModel):
    periodStart: Annotated[date, BeforeValidator(parse_date)]
    periodEnd: Annotated[date, BeforeValidator(parse_date)]

    @field_validator("periodStart", "periodEnd", mode="wrap")
    @classmethod
    def explain_error(
        cls, value: object, handler: ValidatorFunctionWrapHandler, info: ValidationInfo
    ) -> object:
        try:
            return handler(value)
        except ValidationError as error:
            message = FIELD_MESSAGES.get(info.field_name)
            if message:
                raise ValueError(message) from error
            raise

    @model_validator(mode="after")
    def validate_period_order(self) -> "ReportPeriod":
        if self.periodEnd < self.periodStart:
            raise ValueError("Ngày kết thúc (periodEnd) phải lớn hơn hoặc bằng ngày bắt đầu.")
        return self


class ProgressReportCreateRequest(ReportPeriod):
    tutorComment: Annotated[str | None, BeforeValidator(_parse_tutor_comment)] = None


class ScheduleStatusResponse(BaseModel):
    isBehindSchedule: bool
    overdueWeeks: list[int]
    lagWeeks: int


class ProgressReportItemResponse(BaseModel):
    sessionSummary: SessionSummary
    id: UUID
    roadmapId: UUID
    periodStart: date
    periodEnd: date
    sessionsCompleted: int
    planCompletionPercent: float
    averageScore: float | None
    isBehindSchedule: bool
    tutorComment: str | None
    isAuto: bool
    generatedAtUtc: datetime


class ProgressReportPageResponse(BaseModel):
    items: list[ProgressReportItemResponse]
    page: int
    pageSize: int
    totalCount: int
    scheduleStatus: ScheduleStatusResponse
