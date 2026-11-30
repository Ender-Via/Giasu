from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.constants import EDUCATION_LEVELS
from app.core.provinces import normalize_province
from app.core.wards import normalize_ward
from app.schemas.recruitment import TutorRequestSummary

PageNumber = Annotated[int, Field(ge=1, le=2_147_483_647)]
PageSize = Annotated[int, Field(ge=1, le=100)]
FilterFee = Annotated[int, Field(ge=0, le=2_147_483_647)]


class PageQuery(BaseModel):
    page: PageNumber = 1
    pageSize: PageSize = 20


class SearchQuery(PageQuery):
    subjectId: Annotated[int, Field(ge=1, le=32_767)] | None = None
    educationLevel: str | None = None
    teachingMode: Literal["Online", "Offline"] | None = None
    province: str | None = None
    ward: str | None = None
    feeFrom: FilterFee | None = None
    feeTo: FilterFee | None = None
    sort: Literal["match", "newest"] = "match"

    @field_validator(
        "subjectId",
        "educationLevel",
        "teachingMode",
        "province",
        "ward",
        "feeFrom",
        "feeTo",
        mode="before",
    )
    @classmethod
    def allow_empty_filters(cls, value: object) -> object:
        return None if value == "" else value

    @field_validator("sort", mode="before")
    @classmethod
    def allow_empty_sort(cls, value: object) -> object:
        return "match" if value == "" else value

    @field_validator("educationLevel")
    @classmethod
    def check_education_level(cls, value: str | None) -> str | None:
        if value is not None and value not in EDUCATION_LEVELS:
            raise ValueError("Cấp học không hợp lệ.")
        return value

    @field_validator("province")
    @classmethod
    def check_province(cls, value: str | None) -> str | None:
        if value is None:
            return None
        province = normalize_province(value)
        if province is None:
            raise ValueError("Tỉnh/thành không hợp lệ.")
        return province

    @field_validator("ward")
    @classmethod
    def check_ward(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if "\x00" in value:
            raise ValueError("Phường/xã phải từ 1 đến 100 ký tự.")
        ward = normalize_ward(value)
        if not ward or len(value.strip()) > 100:
            raise ValueError("Phường/xã phải từ 1 đến 100 ký tự.")
        return ward

    @model_validator(mode="after")
    def check_filters(self) -> "SearchQuery":
        if self.ward is not None and self.province is None:
            raise ValueError("Chọn tỉnh/thành trước khi lọc phường/xã.")
        if self.feeFrom is not None and self.feeTo is not None and self.feeFrom > self.feeTo:
            raise ValueError("Học phí từ không được lớn hơn học phí đến.")
        return self


class SearchItem(TutorRequestSummary):
    isSaved: bool
    hasOpenApplication: bool
    matchingScore: int | None


class SearchPage(PageQuery):
    items: list[SearchItem]
    totalCount: int
    scoringProfileId: UUID | None


class SavedRequestItem(TutorRequestSummary):
    isSaved: bool = True
    hasOpenApplication: bool
    savedAtUtc: datetime
    isAvailable: bool


class SavedRequestPage(PageQuery):
    items: list[SavedRequestItem]
    totalCount: int
