from collections.abc import Callable
from statistics import mean
from uuid import UUID

from pydantic import ValidationError

from app.core.clock import VIETNAM_TIMEZONE, utc_now
from app.core.recruitment_status import TutorApplicationStatus
from app.repositories.learning_roadmaps import RoadmapRepository
from app.repositories.progress_reports import ProgressReportRepository
from app.repositories.tutor_applications import TutorApplicationRepository
from app.schemas.learning_ai import (
    CommentSuggestion,
    RoadmapAIRequest,
    RoadmapChanges,
    RoadmapSuggestion,
)
from app.schemas.progress_reports import ReportPeriod
from app.services.errors import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    ServiceUnavailableError,
)
from app.services.learning_context import learning_filter
from app.services.learning_roadmaps import DRAFT_REQUIRED
from app.services.openrouter import AI_UNAVAILABLE, OpenRouter
from app.services.progress_reports import (
    ACTIVE_ROADMAP_REQUIRED,
    ROADMAP_NOT_FOUND,
    ProgressReportService,
    compute_schedule_status,
)
from app.services.tutor_applications import APPLICATION_NOT_FOUND

PLAN = (
    "Lập mục tiêu cụ thể 10–1000 ký tự và kế hoạch theo đúng môn, lớp, số tuần, số buổi. "
    "Đánh số liên tục từ 1, mỗi tuần ghi nội dung, bài tập và cách kiểm tra ngắn gọn. "
    "Mỗi tuần có từ 1 đến 7 buổi và 1–1000 ký tự nội dung. "
    "Bám sát yêu cầu của phụ huynh và ghi chú gia sư."
)
EDIT = (
    "Chỉnh bản nháp theo yêu cầu gia sư trong trường instruction. "
    "Chỉ trả những tuần cần thay đổi, giữ số thứ tự và số buổi nếu không được yêu cầu đổi. "
    "Mỗi tuần sửa phải có nội dung đầy đủ (1–1000 ký tự) và từ 1 đến 7 buổi. "
    "Đặt goal là chuỗi rỗng nếu giữ nguyên mục tiêu, nếu sửa thì viết 10–1000 ký tự."
)
COMMENT = (
    "Viết một đoạn nhận xét tiếng Việt cho phụ huynh, 3–5 câu, tối đa 1000 ký tự. "
    "Chỉ sử dụng dữ liệu trong kỳ và trạng thái tiến độ được cung cấp. "
    "Điểm trên 10, mức tiếp thu trên 5. Không suy diễn kết quả bài tập, điểm hoặc xu hướng "
    "khi thiếu dữ liệu. Gợi ý một việc cụ thể cần luyện tiếp."
)


class LearningAIService:
    def __init__(
        self,
        applications: TutorApplicationRepository,
        roadmaps: RoadmapRepository,
        reports: ProgressReportRepository,
        ai: OpenRouter,
    ) -> None:
        self.applications = applications
        self.roadmaps = roadmaps
        self.reports = reports
        self.ai = ai

    def plan(self, tutor_id: UUID, body: RoadmapAIRequest) -> RoadmapSuggestion:
        application = self.applications.get_for_tutor(tutor_id, body.applicationId)
        if application is None:
            raise NotFoundError(APPLICATION_NOT_FOUND)
        if application.status != TutorApplicationStatus.HIRED:
            raise ConflictError("Chỉ gợi ý cho phiếu đã nhận dạy chính thức.")
        status = self.roadmaps.status_for_application(application.id, tutor_id)
        if status not in (None, "Draft"):
            raise ConflictError(DRAFT_REQUIRED)
        request = application.request
        extract = learning_filter(
            request.address,
            request.ward,
            request.province,
            request.parent.phone,
            application.tutor.phone,
            names=(
                request.student.full_name,
                request.parent.user.full_name,
                application.tutor.user.full_name,
            ),
        )
        data = {
            "subject": request.subject.name,
            "educationLevel": request.education_level,
            "grade": request.student.grade_level,
            "sessionsPerWeek": request.sessions_per_week,
            "requirements": extract(request.requirements),
            "weeks": body.weeks,
            "notes": extract(body.notes),
        }
        # Chỉ đọc dữ liệu, trả kết nối về pool trước khi chờ AI.
        self.reports.rollback()
        if body.draft:
            return self._edit(tutor_id, data, body.draft, body.instruction, extract)
        result = self.ai.generate(tutor_id, PLAN, data, RoadmapSuggestion)
        result.planItems.sort(key=lambda item: item.weekNumber)
        if [item.weekNumber for item in result.planItems] != list(range(1, body.weeks + 1)):
            raise ServiceUnavailableError(AI_UNAVAILABLE)
        return result

    def _edit(
        self,
        tutor_id: UUID,
        data: dict,
        draft: RoadmapSuggestion,
        instruction: str | None,
        extract: Callable[[str | None], str],
    ) -> RoadmapSuggestion:
        data["instruction"] = extract(instruction)
        if not data["instruction"]:
            raise InvalidInputError("Hãy mô tả nội dung học tập cần chỉnh sửa cụ thể hơn.")
        data["draft"] = {
            "goal": extract(draft.goal),
            "planItems": [
                {
                    "weekNumber": item.weekNumber,
                    "plannedSessions": item.plannedSessions,
                    "plannedContent": extract(item.plannedContent),
                }
                for item in draft.planItems
            ],
        }
        changes = self.ai.generate(tutor_id, EDIT, data, RoadmapChanges)
        by_week = {item.weekNumber: item for item in changes.planItems}
        if (
            len(by_week) != len(changes.planItems)
            or not by_week.keys() <= {item.weekNumber for item in draft.planItems}
            or not (changes.goal.strip() or by_week)
        ):
            raise ServiceUnavailableError(AI_UNAVAILABLE)
        # Giữ nguyên văn các tuần ngoài phạm vi sửa, kể cả phần không gửi cho AI.
        try:
            return RoadmapSuggestion(
                goal=changes.goal.strip() or draft.goal,
                planItems=[by_week.get(item.weekNumber, item) for item in draft.planItems],
            )
        except ValidationError:
            raise ServiceUnavailableError(AI_UNAVAILABLE) from None

    def comment(self, tutor_id: UUID, roadmap_id: UUID, period: ReportPeriod) -> CommentSuggestion:
        roadmap = self.roadmaps.get_for_participant(roadmap_id, tutor_id, is_tutor=True)
        if roadmap is None:
            raise NotFoundError(ROADMAP_NOT_FOUND)
        if roadmap.status != "Active":
            raise ConflictError(ACTIVE_ROADMAP_REQUIRED)
        today = utc_now().astimezone(VIETNAM_TIMEZONE).date()
        start, end = period.periodStart, period.periodEnd
        ProgressReportService.validate_period_bounds(roadmap, start, end, today)
        sessions, assessments = self.reports.learning_evidence(roadmap_id, start, end)
        if not sessions and not assessments:
            raise InvalidInputError(
                "Kỳ này chưa có buổi hoàn thành hoặc bài kiểm tra để AI viết nhận xét."
            )
        schedule = compute_schedule_status(roadmap, roadmap.plan_items, today)
        request = roadmap.application.request
        extract = learning_filter(
            request.address,
            request.ward,
            request.province,
            roadmap.parent.phone,
            roadmap.tutor.phone,
            names=(
                roadmap.student.full_name,
                roadmap.parent.user.full_name,
                roadmap.tutor.user.full_name,
            ),
        )
        subject = roadmap.subject.name
        self.reports.rollback()
        levels = [s.understanding_level for s in sessions if s.understanding_level is not None]
        # Tổng hợp toàn kỳ và giới hạn phần chi tiết gần nhất để giữ prompt gọn.
        data = {
            "subject": subject,
            "schedule": schedule.model_dump(),
            "completed": len(sessions),
            "averageUnderstanding": round(mean(levels), 2) if levels else None,
            "latestSessions": [
                {
                    "content": extract(s.taught_content)[:240],
                    "homework": extract(s.homework)[:120],
                    "understanding": s.understanding_level,
                    "note": extract(s.tutor_note)[:160],
                }
                for s in sessions[-24:]
            ],
            "assessmentCount": len(assessments),
            "averageScore": (
                float(round(mean(a.score for a in assessments), 2)) if assessments else None
            ),
            "latestAssessments": [
                {
                    "title": extract(a.title)[:100],
                    "score": float(a.score),
                    "target": float(a.target_score) if a.target_score is not None else None,
                    "note": extract(a.note)[:120],
                }
                for a in assessments[-20:]
            ],
        }
        return self.ai.generate(tutor_id, COMMENT, data, CommentSuggestion)
