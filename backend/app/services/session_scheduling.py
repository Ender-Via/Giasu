from datetime import date, datetime, time, timedelta
from uuid import UUID

from app.core.clock import VIETNAM_TIMEZONE, as_utc
from app.db.models import ClassSession, LearningRoadmap
from app.repositories.class_sessions import ClassSessionRepository
from app.schemas.learning_roadmaps import ScheduleSlot
from app.services.audit_logs import AuditLogService

WINDOW_DAYS = 28


def generate_session_window(
    roadmap: LearningRoadmap,
    sessions: ClassSessionRepository,
    audit: AuditLogService,
    actor_id: UUID,
    now: datetime,
) -> int:
    """Sinh một cửa sổ 28 ngày khi đã khóa dòng lộ trình."""
    limit = roadmap.end_date or date.max
    through = roadmap.sessions_generated_through
    if through is not None and through >= limit:
        return 0
    if through is None:
        first = max(roadmap.start_date, now.astimezone(VIETNAM_TIMEZONE).date())
    else:
        first = through + timedelta(days=1)
    if first > limit:
        return 0
    last = first + timedelta(days=min(WINDOW_DAYS - 1, (limit - first).days))

    slots = [ScheduleSlot.model_validate(slot) for slot in roadmap.schedule_slots]
    occupied = [
        (as_utc(start), as_utc(end))
        for start, end in sessions.occupied_windows(
            roadmap.id,
            as_utc(datetime.combine(first, time.min, VIETNAM_TIMEZONE)),
            as_utc(datetime.combine(last, time.max, VIETNAM_TIMEZONE)),
        )
    ]
    created = []
    for offset in range((last - first).days + 1):
        day = first + timedelta(days=offset)
        for slot in slots:
            if slot.dayOfWeek != day.isoweekday():
                continue
            start = as_utc(
                datetime.combine(day, time.fromisoformat(slot.startTime), VIETNAM_TIMEZONE)
            )
            end = as_utc(datetime.combine(day, time.fromisoformat(slot.endTime), VIETNAM_TIMEZONE))
            if any(
                start < existing_end and end > existing_start
                for existing_start, existing_end in occupied
            ):
                continue
            created.append(
                ClassSession(
                    roadmap_id=roadmap.id,
                    scheduled_start_at=start,
                    scheduled_end_at=end,
                    status="Scheduled",
                    created_at=now,
                    updated_at=now,
                )
            )

    roadmap.sessions_generated_through = last
    sessions.add_many(created)
    for session in created:
        audit.record_transition(
            actor_id=actor_id,
            entity="ClassSession",
            entity_id=session.id,
            action="Generate",
            from_status=None,
            to_status="Scheduled",
            created_at=now,
        )
    return len(created)
