from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID, uuid4

from app.core.clock import VIETNAM_TIMEZONE, as_utc, utc_now
from app.db.models import Assessment, LearningRoadmap
from app.repositories.assessments import AssessmentRepository
from app.schemas.assessments import (
    AssessmentItemResponse,
    AssessmentListResponse,
    AssessmentSummaryResponse,
    AssessmentWriteRequest,
)
from app.services.errors import ConflictError, InvalidInputError, NotFoundError

ROADMAP_NOT_FOUND = "Không tìm thấy lộ trình."
ASSESSMENT_NOT_FOUND = "Không tìm thấy bài kiểm tra."
ACTIVE_ROADMAP_REQUIRED = "Chỉ nhập điểm kiểm tra cho lộ trình đang học."


def _to_float(value: Decimal) -> float:
    return float(Decimal(str(value)))


def _to_item_response(assessment: Assessment) -> AssessmentItemResponse:
    return AssessmentItemResponse(
        id=assessment.id,
        roadmapId=assessment.roadmap_id,
        title=assessment.title,
        testDate=assessment.test_date,
        score=_to_float(assessment.score),
        targetScore=(
            _to_float(assessment.target_score) if assessment.target_score is not None else None
        ),
        note=assessment.note,
        createdAtUtc=as_utc(assessment.created_at),
        updatedAtUtc=as_utc(assessment.updated_at),
    )


class AssessmentService:
    def __init__(self, repo: AssessmentRepository) -> None:
        self.repo = repo

    def list_assessments(self, user_id: UUID, roadmap_id: UUID) -> AssessmentListResponse:
        roadmap = self.repo.get_roadmap_for_participant(roadmap_id, user_id)
        if roadmap is None:
            raise NotFoundError(ROADMAP_NOT_FOUND)
        assessments = self.repo.list_by_roadmap(roadmap.id)
        items = [_to_item_response(item) for item in assessments]
        return AssessmentListResponse(
            items=items,
            summary=self._build_summary(assessments),
        )

    def create_assessment(
        self, tutor_id: UUID, roadmap_id: UUID, body: AssessmentWriteRequest
    ) -> AssessmentItemResponse:
        roadmap = self.repo.get_roadmap_for_tutor(roadmap_id, tutor_id, for_update=True)
        if roadmap is None:
            raise NotFoundError(ROADMAP_NOT_FOUND)
        if roadmap.status != "Active":
            raise ConflictError(ACTIVE_ROADMAP_REQUIRED)
        now = utc_now()
        self._validate_test_date(roadmap, body.testDate, now)
        assessment = Assessment(
            id=uuid4(),
            roadmap_id=roadmap.id,
            title=body.title,
            test_date=body.testDate,
            score=body.score,
            target_score=body.targetScore,
            note=body.note,
            created_at=now,
            updated_at=now,
        )
        self.repo.add(assessment)
        self.repo.commit()
        return _to_item_response(assessment)

    def update_assessment(
        self, tutor_id: UUID, assessment_id: UUID, body: AssessmentWriteRequest
    ) -> AssessmentItemResponse:
        roadmap_id = self.repo.get_assessment_roadmap_id(assessment_id, tutor_id)
        if roadmap_id is None:
            raise NotFoundError(ASSESSMENT_NOT_FOUND)
        # Khóa lộ trình trước bài kiểm tra để đồng bộ thứ tự khóa với endpoint kết thúc lộ trình.
        roadmap = self.repo.get_roadmap_for_tutor(roadmap_id, tutor_id, for_update=True)
        if roadmap is None:
            raise NotFoundError(ASSESSMENT_NOT_FOUND)
        if roadmap.status != "Active":
            raise ConflictError(ACTIVE_ROADMAP_REQUIRED)
        found = self.repo.get_assessment_for_tutor(assessment_id, tutor_id, for_update=True)
        if found is None:
            raise NotFoundError(ASSESSMENT_NOT_FOUND)
        assessment, roadmap = found
        if roadmap.status != "Active":
            raise ConflictError(ACTIVE_ROADMAP_REQUIRED)
        now = utc_now()
        self._validate_test_date(roadmap, body.testDate, now)
        self.repo.update_assessment_fields(
            assessment.id,
            title=body.title,
            test_date=body.testDate,
            score=body.score,
            target_score=body.targetScore,
            note=body.note,
            updated_at=now,
        )
        self.repo.commit()
        return AssessmentItemResponse(
            id=assessment.id,
            roadmapId=assessment.roadmap_id,
            title=body.title,
            testDate=body.testDate,
            score=_to_float(body.score),
            targetScore=_to_float(body.targetScore) if body.targetScore is not None else None,
            note=body.note,
            createdAtUtc=as_utc(assessment.created_at),
            updatedAtUtc=as_utc(now),
        )

    def _validate_test_date(
        self, roadmap: LearningRoadmap, test_date: date, now: datetime
    ) -> None:
        today_vn = now.astimezone(VIETNAM_TIMEZONE).date()
        if test_date > today_vn:
            raise InvalidInputError(
                errors=["Ngày kiểm tra (testDate) không được ở tương lai theo giờ Việt Nam."]
            )
        if test_date < roadmap.start_date:
            raise InvalidInputError(
                errors=["Ngày kiểm tra (testDate) không được trước ngày bắt đầu lộ trình."]
            )

    def _build_summary(self, assessments: list[Assessment]) -> AssessmentSummaryResponse:
        if not assessments:
            return AssessmentSummaryResponse(
                count=0,
                averageScore=None,
                latestScore=None,
                latestTargetScore=None,
            )
        total = sum((Decimal(str(item.score)) for item in assessments), Decimal("0"))
        average = (total / Decimal(len(assessments))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        latest = assessments[-1]
        return AssessmentSummaryResponse(
            count=len(assessments),
            averageScore=float(average),
            latestScore=_to_float(latest.score),
            latestTargetScore=(
                _to_float(latest.target_score) if latest.target_score is not None else None
            ),
        )
