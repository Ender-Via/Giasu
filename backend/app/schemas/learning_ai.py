from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StrictInt, model_validator

from app.schemas.learning_roadmaps import PlanItemInput
from app.schemas.recruitment import clean_text

WeekCount = Annotated[StrictInt, Field(ge=1, le=52)]
ShortText = Annotated[str, BeforeValidator(clean_text), Field(min_length=1, max_length=1000)]


class SuggestedWeek(PlanItemInput):
    model_config = ConfigDict(extra="forbid")


class RoadmapSuggestion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    goal: Annotated[str, BeforeValidator(clean_text), Field(min_length=10, max_length=1000)]
    planItems: list[SuggestedWeek] = Field(min_length=1, max_length=52)


class RoadmapChanges(BaseModel):
    model_config = ConfigDict(extra="forbid")
    goal: str = Field(max_length=1000)
    planItems: list[SuggestedWeek] = Field(max_length=52)


class RoadmapAIRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    applicationId: UUID
    weeks: WeekCount
    notes: ShortText | None = None
    draft: RoadmapSuggestion | None = None
    instruction: ShortText | None = None

    @model_validator(mode="after")
    def validate_edit(self) -> "RoadmapAIRequest":
        if bool(self.draft) != bool(self.instruction):
            raise ValueError("Cần có cả bản nháp và yêu cầu chỉnh sửa.")
        if self.draft:
            numbers = {item.weekNumber for item in self.draft.planItems}
            if len(numbers) != len(self.draft.planItems) or len(numbers) != self.weeks:
                raise ValueError("Các tuần của bản nháp phải đủ số lượng và không trùng nhau.")
        return self


class CommentSuggestion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tutorComment: ShortText
