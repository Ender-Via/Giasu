from pydantic import BaseModel, computed_field


class SessionSummary(BaseModel):
    total: int
    scheduled: int
    completed: int
    pendingConfirm: int
    disputed: int
    cancelled: int
    averageUnderstanding: float | None

    @computed_field
    @property
    def completionPercent(self) -> float | None:
        return round(100 * self.completed / self.total, 2) if self.total else None
