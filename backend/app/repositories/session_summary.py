from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.db.models import ClassSession
from app.schemas.session_summary import SessionSummary


def summary_columns():
    """FR-18, FR-22, FR-33 dùng chung cách đếm. Chỉ buổi đã xác nhận tính tiếp thu."""
    status = ClassSession.status
    return (
        func.count(ClassSession.id).label("total"),
        func.count().filter(status == "Scheduled").label("scheduled"),
        func.count().filter(status == "Completed").label("completed"),
        func.count().filter(status == "PendingConfirm").label("pendingConfirm"),
        func.count().filter(status == "Disputed").label("disputed"),
        func.count().filter(status == "Cancelled").label("cancelled"),
        func.avg(ClassSession.understanding_level)
        .filter(status == "Completed")
        .label("averageUnderstanding"),
    )


def to_summary(row) -> SessionSummary:
    average = row.averageUnderstanding
    return SessionSummary(
        total=row.total,
        scheduled=row.scheduled,
        completed=row.completed,
        pendingConfirm=row.pendingConfirm,
        disputed=row.disputed,
        cancelled=row.cancelled,
        averageUnderstanding=(
            float(Decimal(str(average)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
            if average is not None
            else None
        ),
    )


def session_summary(db: Session, *filters: ColumnElement[bool]) -> SessionSummary:
    return to_summary(db.execute(select(*summary_columns()).where(*filters)).one())
