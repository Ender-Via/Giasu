from app.core.clock import as_utc_or_none
from app.db.models import TutorRequest
from app.schemas.recruitment import TutorRequestSummary


def summarize_request(request: TutorRequest) -> TutorRequestSummary:
    return TutorRequestSummary(
        id=request.id,
        title=request.title,
        subjectName=request.subject.name,
        studentGradeLevel=request.student.grade_level,
        educationLevel=request.education_level,
        teachingMode=request.teaching_mode,
        province=request.province,
        ward=request.ward,
        sessionsPerWeek=request.sessions_per_week,
        minFee=request.min_fee,
        maxFee=request.max_fee,
        requirements=request.requirements,
        approvedAtUtc=as_utc_or_none(request.reviewed_at),
    )
