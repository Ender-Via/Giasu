from collections.abc import Sequence
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import exists, func, select, update
from sqlalchemy.orm import Session, selectinload

from app.db.models import (
    ClassSession,
    LearningRoadmap,
    Parent,
    Payment,
    TuitionInvoice,
    Tutor,
)
from app.schemas.tuition_invoices import TuitionInvoiceQuery


class TuitionInvoiceRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_mine(
        self, user_id: UUID, *, is_tutor: bool, query: TuitionInvoiceQuery
    ) -> tuple[list[TuitionInvoice], int]:
        owner = LearningRoadmap.tutor_id if is_tutor else LearningRoadmap.parent_id
        filters = [owner == user_id]
        if query.status is not None:
            filters.append(TuitionInvoice.status == query.status)
        if query.roadmapId is not None:
            filters.append(TuitionInvoice.roadmap_id == query.roadmapId)

        total = int(
            self.db.scalar(
                select(func.count())
                .select_from(TuitionInvoice)
                .join(LearningRoadmap, TuitionInvoice.roadmap_id == LearningRoadmap.id)
                .where(*filters)
            )
            or 0
        )
        offset = (query.page - 1) * query.pageSize
        if total == 0 or offset >= total:
            return [], total
        statement = (
            select(TuitionInvoice)
            .join(LearningRoadmap, TuitionInvoice.roadmap_id == LearningRoadmap.id)
            .options(*self._detail_options())
            .where(*filters)
            .order_by(
                TuitionInvoice.period_month.desc(),
                TuitionInvoice.created_at.desc(),
                TuitionInvoice.id.desc(),
            )
            .offset(offset)
            .limit(query.pageSize)
            .execution_options(populate_existing=True)
        )
        return list(self.db.scalars(statement)), total

    def get_for_participant(
        self, invoice_id: UUID, user_id: UUID, *, is_tutor: bool
    ) -> TuitionInvoice | None:
        owner = LearningRoadmap.tutor_id if is_tutor else LearningRoadmap.parent_id
        statement = (
            select(TuitionInvoice)
            .join(LearningRoadmap, TuitionInvoice.roadmap_id == LearningRoadmap.id)
            .options(*self._detail_options())
            .where(TuitionInvoice.id == invoice_id, owner == user_id)
            .execution_options(populate_existing=True)
        )
        return self.db.scalar(statement)

    def lock_for_parent(self, invoice_id: UUID, parent_id: UUID) -> TuitionInvoice | None:
        return self._lock_for_owner(
            invoice_id, LearningRoadmap.parent_id == parent_id
        )

    def lock_for_tutor(self, invoice_id: UUID, tutor_id: UUID) -> TuitionInvoice | None:
        return self._lock_for_owner(
            invoice_id, LearningRoadmap.tutor_id == tutor_id
        )

    def _lock_for_owner(self, invoice_id: UUID, owner_filter) -> TuitionInvoice | None:  # type: ignore[no-untyped-def]
        statement = (
            select(TuitionInvoice)
            .join(LearningRoadmap, TuitionInvoice.roadmap_id == LearningRoadmap.id)
            .options(*self._detail_options())
            .where(TuitionInvoice.id == invoice_id, owner_filter)
            .with_for_update(of=TuitionInvoice)
            .execution_options(populate_existing=True)
        )
        return self.db.scalar(statement)

    def list_completed_sessions_for_period(
        self, roadmap_id: UUID, *, start_utc: datetime, end_utc: datetime
    ) -> list[ClassSession]:
        statement = (
            select(ClassSession)
            .where(
                ClassSession.roadmap_id == roadmap_id,
                ClassSession.status == "Completed",
                ClassSession.scheduled_start_at >= start_utc,
                ClassSession.scheduled_start_at < end_utc,
            )
            .order_by(ClassSession.scheduled_start_at.asc(), ClassSession.id.asc())
        )
        return list(self.db.scalars(statement))

    def get_payment_by_invoice_id(self, invoice_id: UUID) -> Payment | None:
        return self.db.scalar(
            select(Payment)
            .where(Payment.invoice_id == invoice_id)
            .execution_options(populate_existing=True)
        )

    def mark_paid(self, invoice_id: UUID, now: datetime) -> bool:
        result = self.db.execute(
            update(TuitionInvoice)
            .where(
                TuitionInvoice.id == invoice_id,
                TuitionInvoice.status.in_(("Unpaid", "Overdue")),
            )
            .values(status="Paid", updated_at=now)
        )
        return result.rowcount > 0

    def add_payment(self, payment: Payment) -> None:
        self.db.add(payment)
        self.db.flush()

    def confirm_payment(self, invoice_id: UUID, now: datetime) -> bool:
        result = self.db.execute(
            update(Payment)
            .where(Payment.invoice_id == invoice_id, Payment.confirmed_by_tutor_at.is_(None))
            .values(confirmed_by_tutor_at=now)
        )
        if result.rowcount == 0:
            return False
        self.db.execute(
            update(TuitionInvoice)
            .where(TuitionInvoice.id == invoice_id)
            .values(updated_at=now)
        )
        return True

    def lock_billable_roadmaps(
        self,
        *,
        period_month: date,
        period_start_utc: datetime,
        period_end_utc: datetime,
        limit: int,
        roadmap_id: UUID | None = None,
    ) -> list[LearningRoadmap]:
        has_completed_sessions = exists(
            select(ClassSession.id).where(
                ClassSession.roadmap_id == LearningRoadmap.id,
                ClassSession.status == "Completed",
                ClassSession.scheduled_start_at >= period_start_utc,
                ClassSession.scheduled_start_at < period_end_utc,
            )
        )
        already_invoiced = exists(
            select(TuitionInvoice.id).where(
                TuitionInvoice.roadmap_id == LearningRoadmap.id,
                TuitionInvoice.period_month == period_month,
            )
        )
        statement = (
            select(LearningRoadmap)
            .options(
                selectinload(LearningRoadmap.tutor).selectinload(Tutor.user),
                selectinload(LearningRoadmap.parent).selectinload(Parent.user),
                selectinload(LearningRoadmap.student),
                selectinload(LearningRoadmap.subject),
            )
            .where(
                LearningRoadmap.status.in_(("Active", "Ended")),
                has_completed_sessions,
                ~already_invoiced,
            )
            .order_by(LearningRoadmap.id.asc())
            .limit(limit)
            .with_for_update(of=LearningRoadmap, skip_locked=True)
            .execution_options(populate_existing=True)
        )
        if roadmap_id is not None:
            statement = statement.where(LearningRoadmap.id == roadmap_id)
        return list(self.db.scalars(statement))

    def count_completed_sessions_by_roadmap(
        self,
        roadmap_ids: Sequence[UUID],
        *,
        period_start_utc: datetime,
        period_end_utc: datetime,
    ) -> dict[UUID, int]:
        if not roadmap_ids:
            return {}
        rows = self.db.execute(
            select(ClassSession.roadmap_id, func.count(ClassSession.id))
            .where(
                ClassSession.roadmap_id.in_(roadmap_ids),
                ClassSession.status == "Completed",
                ClassSession.scheduled_start_at >= period_start_utc,
                ClassSession.scheduled_start_at < period_end_utc,
            )
            .group_by(ClassSession.roadmap_id)
        ).all()
        return {roadmap_id: int(count) for roadmap_id, count in rows}

    def has_invoice(self, roadmap_id: UUID, period_month: date) -> bool:
        return bool(
            self.db.scalar(
                select(
                    exists().where(
                        TuitionInvoice.roadmap_id == roadmap_id,
                        TuitionInvoice.period_month == period_month,
                    )
                )
            )
        )

    def add_invoice(self, invoice: TuitionInvoice) -> None:
        self.db.add(invoice)
        self.db.flush()

    def lock_due_overdue_invoices(
        self, *, today_vn: date, limit: int
    ) -> list[TuitionInvoice]:
        statement = (
            select(TuitionInvoice)
            .options(
                selectinload(TuitionInvoice.roadmap).selectinload(LearningRoadmap.parent).selectinload(Parent.user),
                selectinload(TuitionInvoice.roadmap).selectinload(LearningRoadmap.student),
                selectinload(TuitionInvoice.roadmap).selectinload(LearningRoadmap.subject),
            )
            .where(
                TuitionInvoice.status == "Unpaid",
                TuitionInvoice.due_date < today_vn,
            )
            .order_by(
                TuitionInvoice.due_date.asc(),
                TuitionInvoice.created_at.asc(),
                TuitionInvoice.id.asc(),
            )
            .limit(limit)
            .with_for_update(of=TuitionInvoice, skip_locked=True)
            .execution_options(populate_existing=True)
        )
        return list(self.db.scalars(statement))

    def mark_many_overdue(
        self,
        invoice_ids: Sequence[UUID],
        *,
        today_vn: date,
        now: datetime,
    ) -> set[UUID]:
        if not invoice_ids:
            return set()
        statement = (
            update(TuitionInvoice)
            .where(
                TuitionInvoice.id.in_(invoice_ids),
                TuitionInvoice.status == "Unpaid",
                TuitionInvoice.due_date < today_vn,
            )
            .values(status="Overdue", updated_at=now)
            .returning(TuitionInvoice.id)
            .execution_options(synchronize_session=False)
        )
        return set(self.db.scalars(statement))

    def begin_nested(self):  # type: ignore[no-untyped-def]
        return self.db.begin_nested()

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()

    @staticmethod
    def _detail_options():
        return (
            selectinload(TuitionInvoice.payment),
            selectinload(TuitionInvoice.roadmap).selectinload(LearningRoadmap.tutor).selectinload(Tutor.user),
            selectinload(TuitionInvoice.roadmap).selectinload(LearningRoadmap.parent).selectinload(Parent.user),
            selectinload(TuitionInvoice.roadmap).selectinload(LearningRoadmap.student),
            selectinload(TuitionInvoice.roadmap).selectinload(LearningRoadmap.subject),
        )
