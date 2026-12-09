from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import VIETNAM_TIMEZONE, as_utc_or_none
from app.core.constants import NotificationType
from app.core.email_sender import LoggingEmailSender
from app.db.models import (
    ClassSession,
    LearningRoadmap,
    Notification,
    ProgressReport,
    RoadmapPlanItem,
    TuitionInvoice,
    TutorProfile,
    TutorRequest,
)
from app.repositories.notifications import NotificationRepository
from app.repositories.progress_reports import ProgressReportRepository
from app.repositories.session_jobs import SessionJobRepository
from app.services.notifications import NotificationService
from app.services.progress_reports import ProgressReportService
from app.services.session_jobs import SessionJobService
from app.worker.jobs import PeriodicJob, build_default_jobs
from app.worker.runner import main, run_due_jobs
from tests.test_tutor_recruitment import profile_factory as profile_factory
from tests.test_tutor_recruitment import requests_factory as requests_factory
from tests.test_tutor_recruitment import seed_application

pytestmark = pytest.mark.anyio


def _seed_roadmap(
    db_session: Session,
    *,
    tutor,
    profile_factory,
    requests_factory,
    status: str = "Active",
    start_date: date = date(2026, 11, 2),
) -> tuple[LearningRoadmap, object]:
    parent, create_request = requests_factory
    profile = profile_factory(tutor)
    request = create_request(status="Hired")
    application = seed_application(db_session, profile, request, "Hired")
    now = datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc)
    roadmap = LearningRoadmap(
        id=uuid4(),
        application_id=application.id,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        student_id=request.student_id,
        subject_id=request.subject_id,
        goal="Đạt 8.5 điểm Toán học kỳ 1.",
        schedule_slots=[{"dayOfWeek": 2, "startTime": "19:00", "endTime": "20:30"}],
        schedule_note=None,
        fee_per_session=200_000,
        start_date=start_date,
        end_date=None,
        status=status,
        parent_feedback=None,
        submitted_at=now,
        approved_at=now if status in ("Active", "Ended") else None,
        created_at=now,
        updated_at=now,
    )
    db_session.add(roadmap)
    db_session.flush()
    return roadmap, parent


async def test_ac_session_05_tu_xac_nhan_buoi_sau_48h(  # AC-SESSION-05, FR-19, D15, D27
    db_session: Session, tutor, profile_factory, requests_factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = datetime(2026, 12, 6, 10, 0, tzinfo=timezone.utc)
    monkeypatch.setattr("app.services.session_jobs.utc_now", lambda: now)

    roadmap, parent = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
    )

    s1 = ClassSession(
        id=uuid4(),
        roadmap_id=roadmap.id,
        scheduled_start_at=now - timedelta(hours=51),
        scheduled_end_at=now - timedelta(hours=49),
        status="PendingConfirm",
        taught_content="Ôn tập chương 2.",
        understanding_level=4,
        recorded_at=now - timedelta(hours=49),
        created_at=now - timedelta(days=3),
        updated_at=now - timedelta(hours=49),
    )
    s2 = ClassSession(
        id=uuid4(),
        roadmap_id=roadmap.id,
        scheduled_start_at=now - timedelta(days=5, hours=2),
        scheduled_end_at=now - timedelta(days=5),
        status="PendingConfirm",
        taught_content="Gia sư mới ghi nhận cách đây 47 giờ.",
        understanding_level=4,
        recorded_at=now - timedelta(hours=47),
        created_at=now - timedelta(days=6),
        updated_at=now - timedelta(hours=47),
    )
    s3 = ClassSession(
        id=uuid4(),
        roadmap_id=roadmap.id,
        scheduled_start_at=now - timedelta(hours=62),
        scheduled_end_at=now - timedelta(hours=60),
        status="Disputed",
        taught_content="Buổi học đang khiếu nại.",
        understanding_level=3,
        recorded_at=now - timedelta(hours=60),
        dispute_reason="Chưa đủ 90 phút.",
        created_at=now - timedelta(days=4),
        updated_at=now - timedelta(hours=59),
    )
    db_session.add_all([s1, s2, s3])
    db_session.commit()

    service = SessionJobService(
        SessionJobRepository(db_session),
        NotificationService(NotificationRepository(db_session), LoggingEmailSender()),
    )
    assert service.auto_confirm_sessions() == 1
    assert service.auto_confirm_sessions() == 0

    db_session.expire_all()
    s1_after = db_session.get(ClassSession, s1.id)
    s2_after = db_session.get(ClassSession, s2.id)
    s3_after = db_session.get(ClassSession, s3.id)
    assert s1_after is not None and s1_after.status == "Completed"
    assert s1_after.confirmed_at is not None
    assert s2_after is not None and s2_after.status == "PendingConfirm"
    assert s3_after is not None and s3_after.status == "Disputed"

    notis = list(
        db_session.scalars(
            select(Notification).where(Notification.type == NotificationType.SESSION)
        )
    )
    assert len(notis) == 2
    assert {n.recipient_id for n in notis} == {tutor.user_id, parent.user_id}


async def test_d27_dung_moc_48_gio_tinh_theo_moc_muon_hon(  # AC-SESSION-05, FR-19, D27
    db_session: Session,
    tutor,
    profile_factory,
    requests_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime(2026, 12, 6, 10, 0, tzinfo=timezone.utc)
    monkeypatch.setattr("app.services.session_jobs.utc_now", lambda: now)
    roadmap, parent = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
    )
    deadline = now - timedelta(hours=48)
    cases = []
    for recorded, ended in (
        (deadline, deadline - timedelta(hours=1)),
        (deadline - timedelta(hours=1), deadline),
        (deadline + timedelta(seconds=1), deadline - timedelta(hours=1)),
        (deadline - timedelta(hours=1), deadline + timedelta(seconds=1)),
    ):
        session = ClassSession(
            id=uuid4(),
            roadmap_id=roadmap.id,
            scheduled_start_at=ended - timedelta(hours=1),
            scheduled_end_at=ended,
            status="PendingConfirm",
            taught_content="Bài học thử nghiệm",
            understanding_level=4,
            recorded_at=recorded,
            created_at=now - timedelta(days=5),
            updated_at=recorded,
        )
        db_session.add(session)
        cases.append(session)
    db_session.commit()
    service = SessionJobService(
        SessionJobRepository(db_session),
        NotificationService(NotificationRepository(db_session), LoggingEmailSender()),
    )
    assert service.auto_confirm_sessions() == 2
    assert service.auto_confirm_sessions() == 0
    db_session.expire_all()
    assert [(row.status, as_utc_or_none(row.confirmed_at)) for row in cases] == [
        ("Completed", now),
        ("Completed", now),
        ("PendingConfirm", None),
        ("PendingConfirm", None),
    ]
    statement = select(Notification).where(Notification.type == NotificationType.SESSION)
    recipients = [notice.recipient_id for notice in db_session.scalars(statement)]
    assert sorted(recipients) == sorted([parent.user_id, tutor.user_id] * 2)


async def test_ac_session_09_nhac_lich_hoc_truoc_24h(  # AC-SESSION-09, FR-18, D15
    db_session: Session,
    tutor,
    other_tutor,
    profile_factory,
    requests_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime(2026, 12, 6, 10, 0, tzinfo=timezone.utc)
    monkeypatch.setattr("app.services.session_jobs.utc_now", lambda: now)

    roadmap_active, parent = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="Active",
    )
    roadmap_draft, _ = _seed_roadmap(
        db_session,
        tutor=other_tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="Draft",
    )

    s1 = ClassSession(
        id=uuid4(),
        roadmap_id=roadmap_active.id,
        scheduled_start_at=now + timedelta(hours=10),
        scheduled_end_at=now + timedelta(hours=11, minutes=30),
        status="Scheduled",
        reminder_sent_at=None,
        created_at=now,
        updated_at=now,
    )
    s2 = ClassSession(
        id=uuid4(),
        roadmap_id=roadmap_active.id,
        scheduled_start_at=now + timedelta(hours=30),
        scheduled_end_at=now + timedelta(hours=31, minutes=30),
        status="Scheduled",
        reminder_sent_at=None,
        created_at=now,
        updated_at=now,
    )
    s3 = ClassSession(
        id=uuid4(),
        roadmap_id=roadmap_active.id,
        scheduled_start_at=now + timedelta(hours=5),
        scheduled_end_at=now + timedelta(hours=6, minutes=30),
        status="Cancelled",
        reminder_sent_at=None,
        created_at=now,
        updated_at=now,
    )
    s4 = ClassSession(
        id=uuid4(),
        roadmap_id=roadmap_draft.id,
        scheduled_start_at=now + timedelta(hours=8),
        scheduled_end_at=now + timedelta(hours=9, minutes=30),
        status="Scheduled",
        reminder_sent_at=None,
        created_at=now,
        updated_at=now,
    )
    db_session.add_all([s1, s2, s3, s4])
    db_session.commit()

    service = SessionJobService(
        SessionJobRepository(db_session),
        NotificationService(NotificationRepository(db_session), LoggingEmailSender()),
    )
    assert service.remind_upcoming_sessions() == 1
    assert service.remind_upcoming_sessions() == 0

    db_session.expire_all()
    assert db_session.get(ClassSession, s1.id).reminder_sent_at is not None  # type: ignore[union-attr]
    assert db_session.get(ClassSession, s2.id).reminder_sent_at is None  # type: ignore[union-attr]
    assert db_session.get(ClassSession, s3.id).reminder_sent_at is None  # type: ignore[union-attr]
    assert db_session.get(ClassSession, s4.id).reminder_sent_at is None  # type: ignore[union-attr]

    notis = list(
        db_session.scalars(
            select(Notification).where(Notification.type == NotificationType.SESSION)
        )
    )
    assert len(notis) == 2
    assert {n.recipient_id for n in notis} == {tutor.user_id, parent.user_id}


async def test_ac_worker_01_co_lap_loi_va_exit_code(  # AC-WORKER-01, D15
    db_session: Session, tutor, profile_factory, requests_factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = datetime(2026, 12, 6, 10, 0, tzinfo=timezone.utc)
    monkeypatch.setattr("app.services.session_jobs.utc_now", lambda: now)

    roadmap, _ = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="Active",
    )
    session_row = ClassSession(
        id=uuid4(),
        roadmap_id=roadmap.id,
        scheduled_start_at=now + timedelta(hours=6),
        scheduled_end_at=now + timedelta(hours=7, minutes=30),
        status="Scheduled",
        created_at=now,
        updated_at=now,
    )
    db_session.add(session_row)
    db_session.commit()

    def failing_job(db: Session, sender) -> int:
        del sender
        db.add(
            RoadmapPlanItem(
                id=uuid4(),
                roadmap_id=roadmap.id,
                week_number=9,
                planned_content="Ghi tạm rồi ném lỗi để kiểm rollback.",
                planned_sessions=2,
            )
        )
        raise RuntimeError("Lỗi giả lập trong worker.")

    def ok_job(db: Session, sender) -> int:
        return SessionJobService(
            SessionJobRepository(db),
            NotificationService(NotificationRepository(db), sender),
        ).remind_upcoming_sessions()

    jobs = (
        PeriodicJob(name="failing-job", interval_seconds=3600, handler=failing_job),
        PeriodicJob(name="ok-job", interval_seconds=3600, handler=ok_job),
    )

    def make_session() -> Session:
        return Session(bind=db_session.bind, autoflush=False, expire_on_commit=False)

    results = run_due_jobs(
        jobs,
        last_runs={},
        session_factory=make_session,
        email_sender=LoggingEmailSender(),
    )
    assert [(r.name, r.succeeded, r.processed) for r in results] == [
        ("failing-job", False, 0),
        ("ok-job", True, 1),
    ]

    db_session.expire_all()
    assert (
        db_session.scalar(
            select(RoadmapPlanItem.id).where(
                RoadmapPlanItem.roadmap_id == roadmap.id, RoadmapPlanItem.week_number == 9
            )
        )
        is None
    )
    assert db_session.get(ClassSession, session_row.id).reminder_sent_at is not None  # type: ignore[union-attr]

    monkeypatch.setattr("app.worker.runner.SessionLocal", make_session)
    monkeypatch.setattr("app.worker.runner.build_default_jobs", lambda: jobs)
    assert main(["--once"]) == 1

    monkeypatch.setattr(
        "app.worker.runner.build_default_jobs",
        lambda: (PeriodicJob(name="ok-job", interval_seconds=3600, handler=ok_job),),
    )
    assert main(["--once"]) == 0


async def test_ac_worker_02_chay_lap_once_khong_tao_trung(  # AC-WORKER-02, D15, NFR-03
    db_session: Session, tutor, profile_factory, requests_factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    sunday_night = datetime(2026, 12, 6, 20, 30, tzinfo=VIETNAM_TIMEZONE).astimezone(timezone.utc)
    monkeypatch.setattr("app.services.request_expiry.utc_now", lambda: sunday_night)
    monkeypatch.setattr("app.services.session_jobs.utc_now", lambda: sunday_night)
    monkeypatch.setattr("app.services.progress_reports.utc_now", lambda: sunday_night)
    monkeypatch.setattr("app.services.tuition_billing.utc_now", lambda: sunday_night)
    monkeypatch.setattr("app.services.reputation.utc_now", lambda: sunday_night)

    parent, create_request = requests_factory
    profile = profile_factory(tutor)

    expiring_request = create_request(status="Recruiting")
    row_req = db_session.get(TutorRequest, expiring_request.id)
    assert row_req is not None
    row_req.expires_at = sunday_night - timedelta(hours=1)
    row_req.expiry_reminded_at = None

    hired_req = create_request(status="Hired")
    application = seed_application(db_session, profile, hired_req, "Hired")
    roadmap = LearningRoadmap(
        id=uuid4(),
        application_id=application.id,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        student_id=hired_req.student_id,
        subject_id=hired_req.subject_id,
        goal="Đạt 8.5 điểm Toán học kỳ 1.",
        schedule_slots=[{"dayOfWeek": 2, "startTime": "19:00", "endTime": "20:30"}],
        schedule_note=None,
        fee_per_session=200_000,
        start_date=date(2026, 11, 2),
        end_date=None,
        status="Active",
        parent_feedback=None,
        submitted_at=sunday_night - timedelta(days=35),
        approved_at=sunday_night - timedelta(days=35),
        created_at=sunday_night - timedelta(days=35),
        updated_at=sunday_night - timedelta(days=35),
    )
    db_session.add(roadmap)
    db_session.flush()

    db_session.add(
        RoadmapPlanItem(
            id=uuid4(),
            roadmap_id=roadmap.id,
            week_number=1,
            planned_content="Tuần 1 quá hạn.",
            planned_sessions=2,
            is_done=False,
        )
    )
    db_session.add(
        ClassSession(
            id=uuid4(),
            roadmap_id=roadmap.id,
            scheduled_start_at=sunday_night + timedelta(hours=12),
            scheduled_end_at=sunday_night + timedelta(hours=13, minutes=30),
            status="Scheduled",
            created_at=sunday_night,
            updated_at=sunday_night,
        )
    )
    db_session.add(
        ClassSession(
            id=uuid4(),
            roadmap_id=roadmap.id,
            scheduled_start_at=sunday_night - timedelta(hours=52),
            scheduled_end_at=sunday_night - timedelta(hours=50),
            status="PendingConfirm",
            taught_content="Nội dung buổi đã quá 48h.",
            understanding_level=5,
            recorded_at=sunday_night - timedelta(hours=49),
            created_at=sunday_night - timedelta(days=3),
            updated_at=sunday_night - timedelta(hours=49),
        )
    )
    # 1 buổi Completed trong tháng 11 để tuition-monthly-invoice tạo kỳ 2026-11-01 (due 2026-12-07).
    nov_session = datetime(2026, 11, 15, 12, 0, tzinfo=timezone.utc)
    db_session.add(
        ClassSession(
            id=uuid4(),
            roadmap_id=roadmap.id,
            scheduled_start_at=nov_session,
            scheduled_end_at=nov_session + timedelta(hours=1, minutes=30),
            status="Completed",
            taught_content="Buổi học tháng 11.",
            understanding_level=5,
            recorded_at=nov_session + timedelta(hours=2),
            confirmed_at=nov_session + timedelta(hours=3),
            created_at=nov_session - timedelta(days=1),
            updated_at=nov_session + timedelta(hours=3),
        )
    )
    # 1 kỳ tháng 10 Unpaid (due_date 2026-11-07 < 2026-12-06) để job quá hạn xử lý.
    overdue_invoice = TuitionInvoice(
        id=uuid4(),
        roadmap_id=roadmap.id,
        period_month=date(2026, 10, 1),
        session_count=1,
        amount=200_000,
        due_date=date(2026, 11, 7),
        status="Unpaid",
        created_at=sunday_night - timedelta(days=35),
        updated_at=sunday_night - timedelta(days=35),
    )
    db_session.add(overdue_invoice)
    db_session.commit()

    def make_session() -> Session:
        return Session(bind=db_session.bind, autoflush=False, expire_on_commit=False)

    monkeypatch.setattr("app.worker.runner.SessionLocal", make_session)
    assert main(["--once"]) == 0

    first_reports = len(list(db_session.scalars(select(ProgressReport.id))))
    first_invoices = len(list(db_session.scalars(select(TuitionInvoice.id))))
    first_notifications = len(list(db_session.scalars(select(Notification.id))))
    assert first_reports == 1
    assert first_invoices == 2
    # 1 expiry + 2 upcoming + 2 auto-confirm + 1 weekly + 2 behind + 2 invoice + 2 overdue = 12
    assert first_notifications == 12
    db_session.expire_all()
    refreshed_overdue = db_session.get(TuitionInvoice, overdue_invoice.id)
    assert refreshed_overdue is not None
    assert refreshed_overdue.status == "Overdue"

    assert main(["--once"]) == 0
    assert len(list(db_session.scalars(select(ProgressReport.id)))) == first_reports
    assert len(list(db_session.scalars(select(TuitionInvoice.id)))) == first_invoices
    assert len(list(db_session.scalars(select(Notification.id)))) == first_notifications

    default_names = [job.name for job in build_default_jobs()]
    assert default_names == [
        "request-expiry-reminder",
        "session-upcoming-reminder",
        "session-auto-confirm",
        "weekly-progress-report",
        "progress-behind-alert",
        "tuition-monthly-invoice",
        "tuition-overdue-reminder",
        "reputation-score-recalculation",
    ]


async def test_worker_xu_ly_nhieu_batch_va_chan_insert_auto_trung(  # FR-22, FR-23, NFR-03
    db_session: Session,
    tutor,
    other_tutor,
    profile_factory,
    requests_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sunday_night = datetime(2026, 12, 6, 20, 30, tzinfo=VIETNAM_TIMEZONE).astimezone(timezone.utc)
    monkeypatch.setattr("app.services.session_jobs.utc_now", lambda: sunday_night)
    monkeypatch.setattr("app.services.progress_reports.utc_now", lambda: sunday_night)

    r1, _ = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="Active",
        start_date=date(2026, 11, 2),
    )
    r2, _ = _seed_roadmap(
        db_session,
        tutor=other_tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="Active",
        start_date=date(2026, 11, 2),
    )
    # Lộ trình r3 có tuần 3 mới kết thúc 14 ngày (chưa đủ mốc >= 2 tuần) -> không bị chọn cảnh báo.
    r3_req = requests_factory[1](status="Hired")
    tutor_profile = db_session.scalar(
        select(TutorProfile).where(TutorProfile.tutor_id == tutor.user_id)
    )
    assert tutor_profile is not None
    r3_app = seed_application(db_session, tutor_profile, r3_req, "Hired")
    r3 = LearningRoadmap(
        id=uuid4(),
        application_id=r3_app.id,
        tutor_id=tutor.user_id,
        parent_id=r1.parent_id,
        student_id=r3_req.student_id,
        subject_id=r3_req.subject_id,
        goal="Đạt 8.5 điểm Toán học kỳ 1.",
        schedule_slots=[{"dayOfWeek": 2, "startTime": "19:00", "endTime": "20:30"}],
        schedule_note=None,
        fee_per_session=200_000,
        start_date=date(2026, 11, 2),
        end_date=None,
        status="Active",
        parent_feedback=None,
        submitted_at=sunday_night - timedelta(days=30),
        approved_at=sunday_night - timedelta(days=30),
        created_at=sunday_night - timedelta(days=30),
        updated_at=sunday_night - timedelta(days=30),
    )
    db_session.add(r3)
    db_session.flush()

    db_session.add_all(
        [
            RoadmapPlanItem(
                id=uuid4(),
                roadmap_id=r1.id,
                week_number=1,
                planned_content="Tuần 1 quá hạn.",
                planned_sessions=2,
                is_done=False,
            ),
            RoadmapPlanItem(
                id=uuid4(),
                roadmap_id=r2.id,
                week_number=1,
                planned_content="Tuần 1 quá hạn.",
                planned_sessions=2,
                is_done=False,
            ),
            RoadmapPlanItem(
                id=uuid4(),
                roadmap_id=r3.id,
                week_number=3,
                planned_content="Tuần 3 chưa đủ 15 ngày sau kết thúc.",
                planned_sessions=2,
                is_done=False,
            ),
            ClassSession(
                id=uuid4(),
                roadmap_id=r1.id,
                scheduled_start_at=sunday_night + timedelta(hours=4),
                scheduled_end_at=sunday_night + timedelta(hours=5),
                status="Scheduled",
                created_at=sunday_night,
                updated_at=sunday_night,
            ),
            ClassSession(
                id=uuid4(),
                roadmap_id=r2.id,
                scheduled_start_at=sunday_night + timedelta(hours=5),
                scheduled_end_at=sunday_night + timedelta(hours=6),
                status="Scheduled",
                created_at=sunday_night,
                updated_at=sunday_night,
            ),
            ClassSession(
                id=uuid4(),
                roadmap_id=r1.id,
                scheduled_start_at=sunday_night - timedelta(hours=52),
                scheduled_end_at=sunday_night - timedelta(hours=50),
                status="PendingConfirm",
                taught_content="Nội dung buổi 1.",
                understanding_level=4,
                recorded_at=sunday_night - timedelta(hours=49),
                created_at=sunday_night - timedelta(days=3),
                updated_at=sunday_night - timedelta(hours=49),
            ),
            ClassSession(
                id=uuid4(),
                roadmap_id=r2.id,
                scheduled_start_at=sunday_night - timedelta(hours=54),
                scheduled_end_at=sunday_night - timedelta(hours=52),
                status="PendingConfirm",
                taught_content="Nội dung buổi 2.",
                understanding_level=5,
                recorded_at=sunday_night - timedelta(hours=49),
                created_at=sunday_night - timedelta(days=3),
                updated_at=sunday_night - timedelta(hours=49),
            ),
        ]
    )
    db_session.commit()

    session_jobs = SessionJobService(
        SessionJobRepository(db_session),
        NotificationService(NotificationRepository(db_session), LoggingEmailSender()),
    )
    progress_repo = ProgressReportRepository(db_session)
    progress_service = ProgressReportService(
        progress_repo,
        NotificationService(NotificationRepository(db_session), LoggingEmailSender()),
    )

    assert session_jobs.remind_upcoming_sessions(batch_size=1) == 2
    assert session_jobs.auto_confirm_sessions(batch_size=1) == 2
    assert progress_service.generate_weekly_reports(batch_size=1) == 3
    assert progress_service.alert_behind_roadmaps(batch_size=1) == 2

    # Kiểm nhánh try_insert_auto_report gặp trùng ux_progress_reports_auto_period -> trả False.
    duplicate = ProgressReport(
        id=uuid4(),
        roadmap_id=r1.id,
        period_start=date(2026, 11, 30),
        period_end=date(2026, 12, 6),
        sessions_completed=0,
        plan_completion_percent=Decimal("0.0"),
        average_score=None,
        is_behind_schedule=True,
        tutor_comment=None,
        is_auto=True,
        generated_at=sunday_night,
    )
    assert progress_repo.try_insert_auto_report(duplicate) is False


async def test_worker_dong_thoi_postgresql_khong_gui_trung(  # NFR-03, D15, D27, D35
    db_session: Session, tutor, profile_factory, requests_factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    if db_session.bind.dialect.name != "postgresql":
        pytest.skip("Cần PostgreSQL để kiểm khóa hàng khi 4 job mới chạy đồng thời.")

    sunday_night = datetime(2026, 12, 6, 20, 30, tzinfo=VIETNAM_TIMEZONE).astimezone(timezone.utc)
    monkeypatch.setattr("app.services.session_jobs.utc_now", lambda: sunday_night)
    monkeypatch.setattr("app.services.progress_reports.utc_now", lambda: sunday_night)

    roadmap, _ = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="Active",
        start_date=date(2026, 11, 2),
    )
    db_session.add_all(
        [
            RoadmapPlanItem(
                id=uuid4(),
                roadmap_id=roadmap.id,
                week_number=1,
                planned_content="Tuần 1 quá hạn.",
                planned_sessions=2,
                is_done=False,
            ),
            ClassSession(
                id=uuid4(),
                roadmap_id=roadmap.id,
                scheduled_start_at=sunday_night + timedelta(hours=10),
                scheduled_end_at=sunday_night + timedelta(hours=11, minutes=30),
                status="Scheduled",
                created_at=sunday_night,
                updated_at=sunday_night,
            ),
            ClassSession(
                id=uuid4(),
                roadmap_id=roadmap.id,
                scheduled_start_at=sunday_night - timedelta(hours=52),
                scheduled_end_at=sunday_night - timedelta(hours=50),
                status="PendingConfirm",
                taught_content="Nội dung buổi đã quá 48h.",
                understanding_level=5,
                recorded_at=sunday_night - timedelta(hours=49),
                created_at=sunday_night - timedelta(days=3),
                updated_at=sunday_night - timedelta(hours=49),
            ),
        ]
    )
    db_session.commit()

    def run_concurrent(call_fn) -> list[int]:
        barrier = Barrier(2, timeout=5)

        def worker() -> int:
            with Session(db_session.bind, autoflush=False, expire_on_commit=False) as session:
                barrier.wait()
                return call_fn(session)

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(worker) for _ in range(2)]
            return sorted(f.result(timeout=10) for f in futures)

    assert run_concurrent(
        lambda db: SessionJobService(
            SessionJobRepository(db),
            NotificationService(NotificationRepository(db), LoggingEmailSender()),
        ).remind_upcoming_sessions()
    ) == [0, 1]
    assert run_concurrent(
        lambda db: SessionJobService(
            SessionJobRepository(db),
            NotificationService(NotificationRepository(db), LoggingEmailSender()),
        ).auto_confirm_sessions()
    ) == [0, 1]
    assert run_concurrent(
        lambda db: ProgressReportService(
            ProgressReportRepository(db),
            NotificationService(NotificationRepository(db), LoggingEmailSender()),
        ).generate_weekly_reports()
    ) == [0, 1]
    assert run_concurrent(
        lambda db: ProgressReportService(
            ProgressReportRepository(db),
            NotificationService(NotificationRepository(db), LoggingEmailSender()),
        ).alert_behind_roadmaps()
    ) == [0, 1]

    assert len(list(db_session.scalars(select(ProgressReport.id)))) == 1
    # 2 (upcoming) + 2 (auto-confirm) + 1 (weekly report) + 2 (behind alert) = 7
    assert len(list(db_session.scalars(select(Notification.id)))) == 7
