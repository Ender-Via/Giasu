import unicodedata
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, field_validator

from app.schemas.tutor_search import PageQuery

ReputationFlagKindName = Literal["LowRating", "FraudReport"]
ReputationFlagStatusName = Literal["Open", "Handled"]


def _clean_string(value: object, field_label: str) -> str:
    if not isinstance(value, str) or "\x00" in value:
        raise ValueError(f"{field_label} phải là chuỗi ký tự hợp lệ.")
    return unicodedata.normalize("NFC", value).strip()


class ReputationSummary(BaseModel):
    score: float | None
    averageStars: float | None
    reviewCount: int


class MyReputationResponse(ReputationSummary):
    completedSessions: int
    cancelledSessions: int
    resolvedViolations: int
    calculatedAtUtc: datetime | None


class ReviewResponse(BaseModel):
    id: UUID
    stars: int
    comment: str | None
    reply: str | None
    repliedAtUtc: datetime | None
    createdAtUtc: datetime
    reviewerName: str


class RoadmapReviewsResponse(BaseModel):
    canReview: bool
    myReview: ReviewResponse | None
    receivedReview: ReviewResponse | None


class CreateReviewRequest(BaseModel):
    stars: int
    comment: str | None = None

    @field_validator("stars", mode="before")
    @classmethod
    def check_stars(cls, value: object) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("Số sao (stars) phải là số nguyên từ 1 đến 5.")
        if value < 1 or value > 5:
            raise ValueError("Số sao (stars) phải là số nguyên từ 1 đến 5.")
        return value

    @field_validator("comment", mode="before")
    @classmethod
    def check_comment(cls, value: object) -> str | None:
        if value is None:
            return None
        cleaned = _clean_string(value, "Nhận xét (comment)")
        if not cleaned:
            return None
        if len(cleaned) > 1000:
            raise ValueError("Nhận xét (comment) không được vượt quá 1000 ký tự.")
        return cleaned


class ReplyReviewRequest(BaseModel):
    reply: str

    @field_validator("reply", mode="before")
    @classmethod
    def check_reply(cls, value: object) -> str:
        if value is None:
            raise ValueError("Phản hồi (reply) phải từ 1 đến 1000 ký tự.")
        cleaned = _clean_string(value, "Phản hồi (reply)")
        if not 1 <= len(cleaned) <= 1000:
            raise ValueError("Phản hồi (reply) phải từ 1 đến 1000 ký tự.")
        return cleaned


class ReputationFlagQuery(PageQuery):
    status: ReputationFlagStatusName = "Open"

    @field_validator("status", mode="before")
    @classmethod
    def check_status(cls, value: object) -> str:
        if value is None or value == "":
            return "Open"
        if value not in ("Open", "Handled"):
            raise ValueError("Trạng thái (status) chỉ nhận Open hoặc Handled.")
        return str(value)


class ReputationFlagTutorSummary(BaseModel):
    userId: UUID
    fullName: str
    reputationScore: float | None
    reviewCount: int
    oneStarCount: int


class ReputationFlagItem(BaseModel):
    id: UUID
    kind: ReputationFlagKindName
    reason: str
    tutor: ReputationFlagTutorSummary
    reportId: UUID | None
    createdAtUtc: datetime
    handledAtUtc: datetime | None
    handledByName: str | None
    handlingNote: str | None


class ReputationFlagPage(PageQuery):
    items: list[ReputationFlagItem]
    totalCount: int


class HandleReputationFlagRequest(BaseModel):
    note: str

    @field_validator("note", mode="before")
    @classmethod
    def check_note(cls, value: object) -> str:
        if value is None:
            raise ValueError("Ghi chú xử lý (note) phải từ 1 đến 500 ký tự.")
        cleaned = _clean_string(value, "Ghi chú xử lý (note)")
        if not 1 <= len(cleaned) <= 500:
            raise ValueError("Ghi chú xử lý (note) phải từ 1 đến 500 ký tự.")
        return cleaned


class ReputationFlagReviewPage(PageQuery):
    items: list[ReviewResponse]
    totalCount: int
