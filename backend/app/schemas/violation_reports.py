import unicodedata
from datetime import datetime
from typing import Any, Final, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.clock import as_utc
from app.core.constants import SanctionType, ViolationCategory, ViolationReportStatus
from app.schemas.reviews import ReputationSummary

ViolationCategoryName = Literal["Fraud", "NoShow", "Harassment", "Payment", "Other"]
ViolationReportStatusName = Literal["Submitted", "NeedMoreEvidence", "Resolved", "Dismissed"]
SanctionTypeName = Literal["None", "Warning", "FeatureLock", "PermanentBan"]
StoredSanctionTypeName = Literal["Warning", "FeatureLock", "PermanentBan"]
ViolationPartyRoleName = Literal["Tutor", "Parent"]

MAX_VIOLATION_EVIDENCES: Final = 5
DESCRIPTION_MIN_LEN: Final = 20
DESCRIPTION_MAX_LEN: Final = 2000
SUPPLEMENT_NOTE_MIN_LEN: Final = 1
SUPPLEMENT_NOTE_MAX_LEN: Final = 1000
ADMIN_NOTE_MIN_LEN: Final = 1
ADMIN_NOTE_MAX_LEN: Final = 500
FEATURE_LOCK_MIN_DAYS: Final = 30
FEATURE_LOCK_MAX_DAYS: Final = 90

MSG_INVALID_CATEGORY: Final = (
    "Loại vi phạm phải thuộc Fraud, NoShow, Harassment, Payment hoặc Other."
)
MSG_INVALID_STATUS: Final = "Trạng thái báo cáo vi phạm không hợp lệ."
MSG_INVALID_DESCRIPTION: Final = "Mô tả vi phạm phải từ 20 đến 2000 ký tự."
MSG_INVALID_SUPPLEMENT_NOTE: Final = "Ghi chú bổ sung phải từ 1 đến 1000 ký tự."
MSG_TOO_MANY_FILES: Final = f"Tối đa {MAX_VIOLATION_EVIDENCES} tệp minh chứng cho mỗi báo cáo."
MSG_INVALID_EVIDENCE_REQUEST: Final = "Lời nhắn yêu cầu bổ sung phải từ 1 đến 500 ký tự."
MSG_INVALID_DISMISS_REASON: Final = "Lý do bác bỏ bắt buộc và không quá 500 ký tự."
MSG_INVALID_RESOLUTION: Final = "Kết luận xử lý bắt buộc và không quá 500 ký tự."
MSG_INVALID_SANCTION_TYPE: Final = (
    "Loại chế tài phải thuộc None, Warning, FeatureLock hoặc PermanentBan."
)
MSG_INVALID_LOCK_DAYS: Final = "Số ngày khóa tính năng phải từ 30 đến 90 ngày."
MSG_UNEXPECTED_LOCK_DAYS: Final = "Chỉ nhập số ngày khóa khi áp dụng chế tài FeatureLock."
MSG_INVALID_BEFORE_ID: Final = "beforeId phải đi kèm before."


def trim_text(value: str | None) -> str:
    return (value or "").strip()


def _clean_admin_text(value: Any) -> str | None:
    if not isinstance(value, str) or "\x00" in value:
        return None
    cleaned = unicodedata.normalize("NFC", value).strip()
    if not ADMIN_NOTE_MIN_LEN <= len(cleaned) <= ADMIN_NOTE_MAX_LEN:
        return None
    return cleaned


def validate_category(value: str | None) -> str | None:
    cleaned = trim_text(value)
    return cleaned if cleaned in ViolationCategory.ALL else None


def validate_description(value: str | None) -> str | None:
    cleaned = trim_text(value)
    if not DESCRIPTION_MIN_LEN <= len(cleaned) <= DESCRIPTION_MAX_LEN:
        return None
    return cleaned


def validate_supplement_note(value: str | None) -> str | None:
    cleaned = trim_text(value)
    if not SUPPLEMENT_NOTE_MIN_LEN <= len(cleaned) <= SUPPLEMENT_NOTE_MAX_LEN:
        return None
    return cleaned


class ViolationReportCreatedResponse(BaseModel):
    id: UUID
    status: ViolationReportStatusName


class ViolationReportListItemResponse(BaseModel):
    id: UUID
    category: ViolationCategoryName
    status: ViolationReportStatusName
    reportedUserName: str
    evidenceRequest: str | None
    createdAtUtc: datetime
    updatedAtUtc: datetime


class ViolationReportPageResponse(BaseModel):
    items: list[ViolationReportListItemResponse]
    page: int
    pageSize: int
    totalCount: int


class ViolationEvidenceResponse(BaseModel):
    id: UUID
    fileName: str
    url: str | None
    createdAtUtc: datetime


class ViolationReportDetailResponse(BaseModel):
    id: UUID
    applicationId: UUID
    category: ViolationCategoryName
    description: str
    status: ViolationReportStatusName
    reportedUserName: str
    evidences: list[ViolationEvidenceResponse]
    evidenceRequest: str | None
    supplementNote: str | None
    resolution: str | None
    createdAtUtc: datetime
    updatedAtUtc: datetime
    resolvedAtUtc: datetime | None


class AdminViolationReportListItemResponse(BaseModel):
    id: UUID
    category: ViolationCategoryName
    status: ViolationReportStatusName
    reporterName: str
    reportedUserName: str
    createdAtUtc: datetime
    updatedAtUtc: datetime
    resolvedAtUtc: datetime | None


class AdminViolationReportPageResponse(BaseModel):
    items: list[AdminViolationReportListItemResponse]
    page: int
    pageSize: int
    totalCount: int


class ViolationPartyResponse(BaseModel):
    id: UUID
    fullName: str
    role: ViolationPartyRoleName
    email: str
    phone: str | None


class ViolationReportedUserResponse(ViolationPartyResponse):
    reputation: ReputationSummary


class ViolationApplicationSummaryResponse(BaseModel):
    id: UUID
    status: str
    requestId: UUID
    requestTitle: str | None
    subjectName: str
    createdAtUtc: datetime


class ViolationHistoryReportResponse(BaseModel):
    id: UUID
    category: ViolationCategoryName
    status: ViolationReportStatusName
    resolution: str | None
    createdAtUtc: datetime
    resolvedAtUtc: datetime | None


class AccountSanctionResponse(BaseModel):
    id: UUID
    reportId: UUID
    type: StoredSanctionTypeName
    lockedUntilUtc: datetime | None
    reason: str
    createdByName: str
    createdAtUtc: datetime


class ViolationReportedUserHistoryResponse(BaseModel):
    resolvedCountLast6Months: int
    otherReports: list[ViolationHistoryReportResponse]
    sanctions: list[AccountSanctionResponse]


class AdminViolationReportDetailResponse(BaseModel):
    id: UUID
    applicationId: UUID
    category: ViolationCategoryName
    description: str
    status: ViolationReportStatusName
    reporter: ViolationPartyResponse
    reportedUser: ViolationReportedUserResponse
    application: ViolationApplicationSummaryResponse
    evidences: list[ViolationEvidenceResponse]
    evidenceRequest: str | None
    supplementNote: str | None
    resolution: str | None
    handledByName: str | None
    history: ViolationReportedUserHistoryResponse
    suggestedSanction: SanctionTypeName
    createdAtUtc: datetime
    updatedAtUtc: datetime
    resolvedAtUtc: datetime | None


class ViolationReportMessageItemResponse(BaseModel):
    id: UUID
    senderName: str
    content: str
    sentAtUtc: datetime
    isMine: bool


class ViolationReportMessageListResponse(BaseModel):
    items: list[ViolationReportMessageItemResponse]
    hasMore: bool


class ViolationReportMessagesQuery(BaseModel):
    before: datetime | None = None
    beforeId: UUID | None = None
    limit: int = Field(default=50, ge=1, le=100)

    @field_validator("before", mode="after")
    @classmethod
    def normalize_before(cls, value: datetime | None) -> datetime | None:
        return as_utc(value) if value is not None else None

    @model_validator(mode="after")
    def check_before_id(self) -> "ViolationReportMessagesQuery":
        if self.beforeId is not None and self.before is None:
            raise ValueError(MSG_INVALID_BEFORE_ID)
        return self


class RequestEvidenceBody(BaseModel):
    model_config = ConfigDict(validate_default=True)

    message: str | None = None

    @field_validator("message", mode="before")
    @classmethod
    def check_message(cls, value: Any) -> str:
        cleaned = _clean_admin_text(value)
        if cleaned is None:
            raise ValueError(MSG_INVALID_EVIDENCE_REQUEST)
        return cleaned


class DismissViolationBody(BaseModel):
    model_config = ConfigDict(validate_default=True)

    reason: str | None = None

    @field_validator("reason", mode="before")
    @classmethod
    def check_reason(cls, value: Any) -> str:
        cleaned = _clean_admin_text(value)
        if cleaned is None:
            raise ValueError(MSG_INVALID_DISMISS_REASON)
        return cleaned


class ResolveViolationBody(BaseModel):
    model_config = ConfigDict(validate_default=True)

    resolution: str | None = None
    sanctionType: str | None = None
    lockDays: int | None = None

    @field_validator("resolution", mode="before")
    @classmethod
    def check_resolution(cls, value: Any) -> str:
        cleaned = _clean_admin_text(value)
        if cleaned is None:
            raise ValueError(MSG_INVALID_RESOLUTION)
        return cleaned

    @field_validator("sanctionType", mode="before")
    @classmethod
    def check_sanction_type(cls, value: Any) -> str:
        if not isinstance(value, str) or value.strip() not in SanctionType.ALL:
            raise ValueError(MSG_INVALID_SANCTION_TYPE)
        return value.strip()

    @field_validator("lockDays", mode="before")
    @classmethod
    def check_lock_days_type(cls, value: Any) -> int | None:
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(MSG_INVALID_LOCK_DAYS)
        return value

    @model_validator(mode="after")
    def check_lock_days_range(self) -> "ResolveViolationBody":
        if self.sanctionType == SanctionType.FEATURE_LOCK:
            if (
                self.lockDays is None
                or not FEATURE_LOCK_MIN_DAYS <= self.lockDays <= FEATURE_LOCK_MAX_DAYS
            ):
                raise ValueError(MSG_INVALID_LOCK_DAYS)
        elif self.lockDays is not None:
            raise ValueError(MSG_UNEXPECTED_LOCK_DAYS)
        return self


class AccountSanctionSummaryResponse(BaseModel):
    id: UUID
    type: StoredSanctionTypeName
    lockedUntilUtc: datetime | None


class AdminViolationActionResponse(BaseModel):
    id: UUID
    status: ViolationReportStatusName
    evidenceRequest: str | None
    resolution: str | None
    sanction: AccountSanctionSummaryResponse | None
    updatedAtUtc: datetime
    resolvedAtUtc: datetime | None


assert set(ViolationCategory.ALL) == {"Fraud", "NoShow", "Harassment", "Payment", "Other"}
assert set(ViolationReportStatus.ALL) == {"Submitted", "NeedMoreEvidence", "Resolved", "Dismissed"}
assert set(SanctionType.ALL) == {"None", "Warning", "FeatureLock", "PermanentBan"}
