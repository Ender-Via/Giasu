from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, field_validator

from app.schemas.recruitment import clean_text
from app.schemas.reviews import ReputationSummary
from app.schemas.tutor_applications import ApplicationDetail, ApplicationQuery, ApplicationResult
from app.schemas.tutor_search import PageQuery


def _optional_note(value: object, field: str) -> str | None:
    if value is None:
        return None
    cleaned = clean_text(value)
    if not isinstance(value, str) or "\x00" in value or (cleaned and len(cleaned) > 500):
        raise ValueError(f"{field} phải là văn bản không quá 500 ký tự.")
    return cleaned


class CandidateDecision(BaseModel):
    reason: str | None = None

    @field_validator("reason", mode="before")
    @classmethod
    def check_reason(cls, value: object) -> str | None:
        return _optional_note(value, "Lý do")


class TrialInvitation(BaseModel):
    trialScheduledAtUtc: AwareDatetime
    trialNote: str | None = None

    @field_validator("trialNote", mode="before")
    @classmethod
    def check_note(cls, value: object) -> str | None:
        return _optional_note(value, "Ghi chú dạy thử")


class CandidateTutor(BaseModel):
    fullName: str
    verificationStatus: str
    avatarUrl: str | None = None


class CandidateTutorContact(CandidateTutor):
    phone: str


class CandidateProfile(BaseModel):
    id: UUID
    title: str
    subjectNames: list[str]
    educationLevel: str
    teachingMode: str
    province: str
    teachingWards: list[str]
    expectedFeePerSession: int
    evidenceCount: int


class CandidateProfileDetail(CandidateProfile):
    description: str | None


class CandidateItem(ApplicationResult):
    createdAtUtc: datetime
    updatedAtUtc: datetime
    tutor: CandidateTutor
    profile: CandidateProfile
    trialScheduledAtUtc: datetime | None
    conversationId: UUID | None = None


class CandidateReview(BaseModel):
    id: UUID
    stars: int
    comment: str | None
    createdAtUtc: datetime


class CandidateDetail(ApplicationDetail):
    tutor: CandidateTutorContact | CandidateTutor
    profile: CandidateProfileDetail
    reputation: ReputationSummary
    university: str | None
    completedSessions: int
    recentReviews: list[CandidateReview]


class CandidateQuery(ApplicationQuery):
    group: Literal["waiting", "trial", "closed"] | None = None


class CandidatePage(PageQuery):
    items: list[CandidateItem]
    totalCount: int
