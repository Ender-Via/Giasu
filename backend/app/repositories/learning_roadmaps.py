from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session, joinedload

from app.db.models import LearningRoadmap, Parent, RoadmapPlanItem, Tutor, TutorApplication
from app.schemas.learning_roadmaps import PlanItemInput, RoadmapQuery


class RoadmapRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_ids_by_application_ids(self, application_ids: list[UUID]) -> dict[UUID, UUID]:
        if not application_ids:
            return {}
        rows = self.db.execute(
            select(LearningRoadmap.application_id, LearningRoadmap.id).where(
                LearningRoadmap.application_id.in_(application_ids)
            )
        )
        return {application_id: roadmap_id for application_id, roadmap_id in rows}

    def status_for_application(self, application_id: UUID, tutor_id: UUID) -> str | None:
        return self.db.scalar(
            select(LearningRoadmap.status).where(
                LearningRoadmap.application_id == application_id,
                LearningRoadmap.tutor_id == tutor_id,
            )
        )

    def list_mine(
        self, user_id: UUID, *, is_tutor: bool, query: RoadmapQuery
    ) -> tuple[list[LearningRoadmap], int]:
        owner = LearningRoadmap.tutor_id if is_tutor else LearningRoadmap.parent_id
        filters = [owner == user_id]
        if query.status is not None:
            filters.append(LearningRoadmap.status == query.status)
        total = int(
            self.db.scalar(select(func.count()).select_from(LearningRoadmap).where(*filters)) or 0
        )
        offset = (query.page - 1) * query.pageSize
        if total == 0 or offset >= total:
            return [], total
        statement = (
            select(LearningRoadmap)
            .options(*self._summary_options())
            .where(*filters)
            .order_by(LearningRoadmap.updated_at.desc(), LearningRoadmap.id.desc())
            .offset(offset)
            .limit(query.pageSize)
        )
        return list(self.db.scalars(statement)), total

    def get_participant_header(
        self, roadmap_id: UUID, user_id: UUID, *, is_tutor: bool
    ) -> LearningRoadmap | None:
        owner = LearningRoadmap.tutor_id if is_tutor else LearningRoadmap.parent_id
        return self.db.scalar(
            select(LearningRoadmap).where(LearningRoadmap.id == roadmap_id, owner == user_id)
        )

    def get_for_participant(
        self, roadmap_id: UUID, user_id: UUID, *, is_tutor: bool, for_update: bool = False
    ) -> LearningRoadmap | None:
        owner = LearningRoadmap.tutor_id if is_tutor else LearningRoadmap.parent_id
        statement = (
            select(LearningRoadmap)
            .where(LearningRoadmap.id == roadmap_id, owner == user_id)
            .execution_options(populate_existing=True)
        )
        if for_update:
            return self.db.scalar(statement.with_for_update())
        # Đọc nội dung và kế hoạch cùng lúc để không trộn dữ liệu từ hai lần lưu nháp.
        statement = statement.options(
            *self._summary_options(),
            joinedload(LearningRoadmap.application).joinedload(TutorApplication.request),
            joinedload(LearningRoadmap.plan_items),
        )
        return self.db.execute(statement).unique().scalar_one_or_none()

    def add(self, roadmap: LearningRoadmap) -> None:
        self.db.add(roadmap)
        self.db.flush()

    def replace_plan(self, roadmap_id: UUID, plan: list[PlanItemInput]) -> None:
        self.db.execute(delete(RoadmapPlanItem).where(RoadmapPlanItem.roadmap_id == roadmap_id))
        self.db.add_all(
            RoadmapPlanItem(
                roadmap_id=roadmap_id,
                week_number=item.weekNumber,
                planned_content=item.plannedContent,
                planned_sessions=item.plannedSessions,
            )
            for item in plan
        )

    def get_plan_item(self, roadmap_id: UUID, item_id: UUID) -> RoadmapPlanItem | None:
        return self.db.scalar(
            select(RoadmapPlanItem)
            .where(RoadmapPlanItem.roadmap_id == roadmap_id, RoadmapPlanItem.id == item_id)
            .execution_options(populate_existing=True)
        )

    def transition(
        self, roadmap_id: UUID, before: str, after: str, now: datetime, **fields: object
    ) -> bool:
        result = self.db.execute(
            update(LearningRoadmap)
            .where(LearningRoadmap.id == roadmap_id, LearningRoadmap.status == before)
            .values(status=after, updated_at=now, **fields)
        )
        return result.rowcount > 0

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()

    @staticmethod
    def _summary_options():
        return (
            joinedload(LearningRoadmap.tutor).joinedload(Tutor.user),
            joinedload(LearningRoadmap.parent).joinedload(Parent.user),
            joinedload(LearningRoadmap.student),
            joinedload(LearningRoadmap.subject),
        )
