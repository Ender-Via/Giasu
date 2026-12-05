import unicodedata
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated
from uuid import UUID

from pydantic import (
    BaseModel,
    BeforeValidator,
    Field,
    ValidationError,
    ValidationInfo,
    ValidatorFunctionWrapHandler,
    field_validator,
)

from app.schemas.learning_roadmaps import parse_date
from app.schemas.recruitment import clean_text

FIELD_MESSAGES = {
    "title": "Tên bài kiểm tra (title) phải từ 2 đến 150 ký tự.",
    "testDate": "Ngày kiểm tra (testDate) phải theo định dạng yyyy-MM-dd.",
}


def _parse_score(value: object, field_label: str, *, required: bool) -> Decimal | None:
    if value is None:
        if required:
            raise ValueError(f"{field_label} không được để trống.")
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal, str)):
        raise ValueError(f"{field_label} phải là số trong khoảng từ 0 đến 10.")
    raw = value.strip() if isinstance(value, str) else str(value)
    if not raw:
        raise ValueError(f"{field_label} không được để trống.")
    try:
        parsed = Decimal(raw)
    except InvalidOperation as error:
        raise ValueError(f"{field_label} phải là số trong khoảng từ 0 đến 10.") from error
    if not parsed.is_finite():
        raise ValueError(f"{field_label} phải là số trong khoảng từ 0 đến 10.")
    if parsed < Decimal("0") or parsed > Decimal("10"):
        raise ValueError(f"{field_label} phải nằm trong khoảng từ 0 đến 10.")
    normalized = parsed.normalize()
    exponent = normalized.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -2:
        raise ValueError(f"{field_label} chỉ được tối đa 2 chữ số thập phân.")
    return parsed.quantize(Decimal("0.01"))


def _parse_required_score(value: object) -> Decimal:
    parsed = _parse_score(value, "Điểm kiểm tra (score)", required=True)
    assert parsed is not None
    return parsed


def _parse_optional_score(value: object) -> Decimal | None:
    return _parse_score(value, "Điểm mục tiêu (targetScore)", required=False)


def _parse_note(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or "\x00" in value:
        raise ValueError("Nhận xét (note) tối đa 500 ký tự.")
    cleaned = unicodedata.normalize("NFC", value).strip()
    if not cleaned:
        return None
    if len(cleaned) > 500:
        raise ValueError("Nhận xét (note) tối đa 500 ký tự.")
    return cleaned


class AssessmentWriteRequest(BaseModel):
    title: Annotated[str, BeforeValidator(clean_text), Field(min_length=2, max_length=150)]
    testDate: Annotated[date, BeforeValidator(parse_date)]
    score: Annotated[Decimal, BeforeValidator(_parse_required_score)]
    targetScore: Annotated[Decimal | None, BeforeValidator(_parse_optional_score)] = None
    note: Annotated[str | None, BeforeValidator(_parse_note)] = None

    @field_validator("title", "testDate", mode="wrap")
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


class AssessmentItemResponse(BaseModel):
    id: UUID
    roadmapId: UUID
    title: str
    testDate: date
    score: float
    targetScore: float | None
    note: str | None
    createdAtUtc: datetime
    updatedAtUtc: datetime


class AssessmentSummaryResponse(BaseModel):
    count: int
    averageScore: float | None
    latestScore: float | None
    latestTargetScore: float | None


class AssessmentListResponse(BaseModel):
    items: list[AssessmentItemResponse]
    summary: AssessmentSummaryResponse
