from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import and_, case, exists, func, select
from sqlalchemy.orm import Session

from app.core.constants import (
    SanctionType,
    TutorProfileStatus,
    VerificationStatus,
    ViolationReportStatus,
)
from app.core.recruitment_status import TutorApplicationStatus, TutorRequestStatus
from app.db.models import (
    AccountSanction,
    Assessment,
    AuditLog,
    LearningRoadmap,
    ReputationFlag,
    RoadmapPlanItem,
    StudentVerification,
    TuitionInvoice,
    TutorApplication,
    TutorProfile,
    TutorRequest,
    ViolationReport,
)
from app.repositories.sql_expressions import AddDays

BEHIND_DAYS_OFFSET = 14


@dataclass(frozen=True)
class QueueCounts:
    pending_profiles: int
    pending_requests: int
    pending_verifications: int
    open_violation_reports: int
    open_reputation_flags: int


@dataclass(frozen=True)
class RequestStats:
    created: int
    approved: int
    hired: int
    closed: int
    recruiting_now: int


@dataclass(frozen=True)
class FunnelStats:
    applications: int
    viewed: int
    trial_invited: int
    hired: int


@dataclass(frozen=True)
class RoadmapStats:
    active_now: int
    behind: int
    started_in_range: int
    ended_in_range: int


@dataclass(frozen=True)
class AssessmentStats:
    count: int
    score_sum: Decimal | float | None


@dataclass(frozen=True)
class TuitionStats:
    invoice_count: int
    invoiced_amount: int
    paid_amount: int
    overdue_count: int
    overdue_amount: int


@dataclass(frozen=True)
class ViolationStats:
    reports_created: int
    resolved: int
    dismissed: int
    warning: int
    feature_lock: int
    permanent_ban: int


class AdminDashboardRepository:
    """Repository chỉ đọc tổng hợp số liệu thống kê quản trị (FR-33, D11, NFR-01)."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_queue_counts(self) -> QueueCounts:
        row = self.db.execute(
            select(
                select(func.count(TutorProfile.id))
                .where(TutorProfile.status == TutorProfileStatus.PENDING_REVIEW)
                .scalar_subquery()
                .label("pending_profiles"),
                select(func.count(TutorRequest.id))
                .where(TutorRequest.status == TutorRequestStatus.PENDING_REVIEW)
                .scalar_subquery()
                .label("pending_requests"),
                select(func.count(StudentVerification.id))
                .where(StudentVerification.status == VerificationStatus.PENDING)
                .scalar_subquery()
                .label("pending_verifications"),
                select(func.count(ViolationReport.id))
                .where(ViolationReport.status.in_(ViolationReportStatus.ACTIVE))
                .scalar_subquery()
                .label("open_violation_reports"),
                select(func.count(ReputationFlag.id))
                .where(ReputationFlag.handled_at.is_(None))
                .scalar_subquery()
                .label("open_reputation_flags"),
            )
        ).one()
        return QueueCounts(
            pending_profiles=int(row.pending_profiles or 0),
            pending_requests=int(row.pending_requests or 0),
            pending_verifications=int(row.pending_verifications or 0),
            open_violation_reports=int(row.open_violation_reports or 0),
            open_reputation_flags=int(row.open_reputation_flags or 0),
        )

    def get_request_stats(
        self, start_utc: datetime, end_exclusive_utc: datetime
    ) -> RequestStats:
        request_row = self.db.execute(
            select(
                func.coalesce(
                    func.sum(
                        case(
                            (
                                and_(
                                    TutorRequest.created_at >= start_utc,
                                    TutorRequest.created_at < end_exclusive_utc,
                                ),
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ).label("created"),
                func.coalesce(
                    func.sum(
                        case(
                            (TutorRequest.status == TutorRequestStatus.RECRUITING, 1),
                            else_=0,
                        )
                    ),
                    0,
                ).label("recruiting_now"),
            )
        ).one()

        audit_row = self.db.execute(
            select(
                func.count(
                    func.distinct(
                        case(
                            (
                                and_(
                                    AuditLog.from_status == TutorRequestStatus.PENDING_REVIEW,
                                    AuditLog.to_status == TutorRequestStatus.RECRUITING,
                                ),
                                AuditLog.entity_id,
                            )
                        )
                    )
                ).label("approved"),
                func.count(
                    func.distinct(
                        case(
                            (AuditLog.to_status == TutorRequestStatus.HIRED, AuditLog.entity_id)
                        )
                    )
                ).label("hired"),
                func.count(
                    func.distinct(
                        case(
                            (AuditLog.to_status == TutorRequestStatus.CLOSED, AuditLog.entity_id)
                        )
                    )
                ).label("closed"),
            ).where(
                AuditLog.entity == "TutorRequest",
                AuditLog.created_at >= start_utc,
                AuditLog.created_at < end_exclusive_utc,
            )
        ).one()

        return RequestStats(
            created=int(request_row.created or 0),
            approved=int(audit_row.approved or 0),
            hired=int(audit_row.hired or 0),
            closed=int(audit_row.closed or 0),
            recruiting_now=int(request_row.recruiting_now or 0),
        )

    def get_funnel_stats(
        self, start_utc: datetime, end_exclusive_utc: datetime
    ) -> FunnelStats:
        viewed_statuses = (
            TutorApplicationStatus.VIEWED,
            TutorApplicationStatus.TRIAL_INVITED,
            TutorApplicationStatus.HIRED,
            TutorApplicationStatus.NOT_HIRED,
        )
        trial_statuses = (
            TutorApplicationStatus.TRIAL_INVITED,
            TutorApplicationStatus.HIRED,
            TutorApplicationStatus.NOT_HIRED,
        )
        row = self.db.execute(
            select(
                func.count(TutorApplication.id).label("applications"),
                func.coalesce(
                    func.sum(case((TutorApplication.status.in_(viewed_statuses), 1), else_=0)),
                    0,
                ).label("viewed"),
                func.coalesce(
                    func.sum(case((TutorApplication.status.in_(trial_statuses), 1), else_=0)),
                    0,
                ).label("trial_invited"),
                func.coalesce(
                    func.sum(
                        case((TutorApplication.status == TutorApplicationStatus.HIRED, 1), else_=0)
                    ),
                    0,
                ).label("hired"),
            ).where(
                TutorApplication.created_at >= start_utc,
                TutorApplication.created_at < end_exclusive_utc,
            )
        ).one()
        return FunnelStats(
            applications=int(row.applications or 0),
            viewed=int(row.viewed or 0),
            trial_invited=int(row.trial_invited or 0),
            hired=int(row.hired or 0),
        )

    def get_roadmap_stats(
        self, start_utc: datetime, end_exclusive_utc: datetime, today_vn: date
    ) -> RoadmapStats:
        has_overdue_plan = exists(
            select(RoadmapPlanItem.id).where(
                and_(
                    RoadmapPlanItem.roadmap_id == LearningRoadmap.id,
                    RoadmapPlanItem.is_done.is_(False),
                    AddDays(
                        LearningRoadmap.start_date,
                        RoadmapPlanItem.week_number * 7 + BEHIND_DAYS_OFFSET,
                    )
                    <= today_vn,
                )
            )
        )
        row = self.db.execute(
            select(
                func.coalesce(
                    func.sum(case((LearningRoadmap.status == "Active", 1), else_=0)),
                    0,
                ).label("active_now"),
                func.coalesce(
                    func.sum(
                        case(
                            (and_(LearningRoadmap.status == "Active", has_overdue_plan), 1),
                            else_=0,
                        )
                    ),
                    0,
                ).label("behind"),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                and_(
                                    LearningRoadmap.approved_at >= start_utc,
                                    LearningRoadmap.approved_at < end_exclusive_utc,
                                ),
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ).label("started_in_range"),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                and_(
                                    LearningRoadmap.ended_at >= start_utc,
                                    LearningRoadmap.ended_at < end_exclusive_utc,
                                ),
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ).label("ended_in_range"),
            )
        ).one()
        return RoadmapStats(
            active_now=int(row.active_now or 0),
            behind=int(row.behind or 0),
            started_in_range=int(row.started_in_range or 0),
            ended_in_range=int(row.ended_in_range or 0),
        )

    def get_assessment_stats(self, from_date: date, to_date: date) -> AssessmentStats:
        row = self.db.execute(
            select(
                func.count(Assessment.id).label("count"),
                func.sum(Assessment.score).label("score_sum"),
            ).where(
                Assessment.test_date >= from_date,
                Assessment.test_date <= to_date,
            )
        ).one()
        return AssessmentStats(count=int(row.count or 0), score_sum=row.score_sum)

    def get_tuition_stats(self, from_month: date, to_month: date) -> TuitionStats:
        row = self.db.execute(
            select(
                func.count(TuitionInvoice.id).label("invoice_count"),
                func.coalesce(func.sum(TuitionInvoice.amount), 0).label("invoiced_amount"),
                func.coalesce(
                    func.sum(
                        case((TuitionInvoice.status == "Paid", TuitionInvoice.amount), else_=0)
                    ),
                    0,
                ).label("paid_amount"),
                func.coalesce(
                    func.sum(case((TuitionInvoice.status == "Overdue", 1), else_=0)),
                    0,
                ).label("overdue_count"),
                func.coalesce(
                    func.sum(
                        case((TuitionInvoice.status == "Overdue", TuitionInvoice.amount), else_=0)
                    ),
                    0,
                ).label("overdue_amount"),
            ).where(
                TuitionInvoice.period_month >= from_month,
                TuitionInvoice.period_month <= to_month,
            )
        ).one()
        return TuitionStats(
            invoice_count=int(row.invoice_count or 0),
            invoiced_amount=int(row.invoiced_amount or 0),
            paid_amount=int(row.paid_amount or 0),
            overdue_count=int(row.overdue_count or 0),
            overdue_amount=int(row.overdue_amount or 0),
        )

    def get_violation_stats(
        self, start_utc: datetime, end_exclusive_utc: datetime
    ) -> ViolationStats:
        report_row = self.db.execute(
            select(
                func.coalesce(
                    func.sum(
                        case(
                            (
                                and_(
                                    ViolationReport.created_at >= start_utc,
                                    ViolationReport.created_at < end_exclusive_utc,
                                ),
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ).label("reports_created"),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                and_(
                                    ViolationReport.status == ViolationReportStatus.RESOLVED,
                                    ViolationReport.resolved_at >= start_utc,
                                    ViolationReport.resolved_at < end_exclusive_utc,
                                ),
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ).label("resolved"),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                and_(
                                    ViolationReport.status == ViolationReportStatus.DISMISSED,
                                    ViolationReport.resolved_at >= start_utc,
                                    ViolationReport.resolved_at < end_exclusive_utc,
                                ),
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ).label("dismissed"),
            )
        ).one()

        sanction_rows = self.db.execute(
            select(AccountSanction.type, func.count(AccountSanction.id))
            .where(
                AccountSanction.created_at >= start_utc,
                AccountSanction.created_at < end_exclusive_utc,
            )
            .group_by(AccountSanction.type)
        ).all()
        sanction_counts = {str(sanction_type): int(count) for sanction_type, count in sanction_rows}

        return ViolationStats(
            reports_created=int(report_row.reports_created or 0),
            resolved=int(report_row.resolved or 0),
            dismissed=int(report_row.dismissed or 0),
            warning=sanction_counts.get(SanctionType.WARNING, 0),
            feature_lock=sanction_counts.get(SanctionType.FEATURE_LOCK, 0),
            permanent_ban=sanction_counts.get(SanctionType.PERMANENT_BAN, 0),
        )
