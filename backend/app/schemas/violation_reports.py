from datetime import datetime
from typing import Final, Literal
from uuid import UUID

from pydantic import BaseModel

from app.core.constants import ViolationCategory, ViolationReportStatus

ViolationCategoryName = Literal["Fraud", "NoShow", "Harassment", "Payment", "Other"]
ViolationReportStatusName = Literal["Submitted", "NeedMoreEvidence", "Resolved", "Dismissed"]

MAX_VIOLATION_EVIDENCES: Final = 5
DESCRIPTION_MIN_LEN: Final = 20
DESCRIPTION_MAX_LEN: Final = 2000
SUPPLEMENT_NOTE_MIN_LEN: Final = 1
SUPPLEMENT_NOTE_MAX_LEN: Final = 1000

MSG_INVALID_CATEGORY: Final = (
    "Loại vi phạm phải thuộc Fraud, NoShow, Harassment, Payment hoặc Other."
)
MSG_INVALID_DESCRIPTION: Final = "Mô tả vi phạm phải từ 20 đến 2000 ký tự."
MSG_INVALID_SUPPLEMENT_NOTE: Final = "Ghi chú bổ sung phải từ 1 đến 1000 ký tự."
MSG_TOO_MANY_FILES: Final = f"Tối đa {MAX_VIOLATION_EVIDENCES} tệp minh chứng cho mỗi báo cáo."


def trim_text(value: str | None) -> str:
    return (value or "").strip()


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


assert set(ViolationCategory.ALL) == {"Fraud", "NoShow", "Harassment", "Payment", "Other"}
assert set(ViolationReportStatus.ALL) == {"Submitted", "NeedMoreEvidence", "Resolved", "Dismissed"}
