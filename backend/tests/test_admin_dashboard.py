from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.constants import (
    ReputationFlagKind,
    SanctionType,
    TutorProfileStatus,
    VerificationStatus,
    ViolationCategory,
    ViolationReportStatus,
)
from app.core.recruitment_status import TutorApplicationStatus, TutorRequestStatus
from app.db.models import (
    AccountSanction,
    Assessment,
    AuditLog,
    ClassSession,
    LearningRoadmap,
    Notification,
    ReputationFlag,
    RoadmapPlanItem,
    StudentVerification,
    TuitionInvoice,
    TutorRequest,
    User,
    ViolationReport,
)
from tests.test_tutor_recruitment import profile_factory as profile_factory
from tests.test_tutor_recruitment import requests_factory as requests_factory
from tests.test_tutor_recruitment import seed_application

pytestmark = pytest.mark.anyio

ENDPOINT = "/api/admin/dashboard"
# 07/12/2026 09:15 giờ Việt Nam (UTC+7) = 02:15 UTC
FIXED_NOW_UTC = datetime(2026, 12, 7, 2, 15, tzinfo=timezone.utc)


@pytest.fixture
def admin(make_account):
    return make_account(1)


@pytest.fixture
def freeze_now(monkeypatch):
    monkeypatch.setattr("app.services.admin_dashboard.utc_now", lambda: FIXED_NOW_UTC)
    return FIXED_NOW_UTC


def _seed_roadmap_with_plan(
    db_session: Session,
    *,
    tutor_id: UUID,
    parent_id: UUID,
    student_id: UUID,
    subject_id: int,
    application_id: UUID,
    status: str,
    start_date: date,
    approved_at: datetime | None,
    ended_at: datetime | None,
    plan_items: list[tuple[int, bool, datetime | None]],
) -> LearningRoadmap:
    now = datetime(2026, 11, 1, 10, 0, tzinfo=timezone.utc)
    roadmap = LearningRoadmap(
        id=uuid4(),
        application_id=application_id,
        tutor_id=tutor_id,
        parent_id=parent_id,
        student_id=student_id,
        subject_id=subject_id,
        goal="Mục tiêu ôn tập Toán lớp 11 học kỳ 1.",
        schedule_slots=[{"dayOfWeek": 2, "startTime": "19:00", "endTime": "20:30"}],
        schedule_note=None,
        fee_per_session=200_000,
        start_date=start_date,
        end_date=None,
        status=status,
        parent_feedback=None,
        submitted_at=now,
        approved_at=approved_at,
        ended_at=ended_at,
        created_at=now,
        updated_at=now,
    )
    db_session.add(roadmap)
    db_session.flush()
    for week_number, is_done, behind_alerted_at in plan_items:
        db_session.add(
            RoadmapPlanItem(
                id=uuid4(),
                roadmap_id=roadmap.id,
                week_number=week_number,
                planned_content=f"Nội dung tuần {week_number}",
                planned_sessions=2,
                is_done=is_done,
                behind_alerted_at=behind_alerted_at,
            )
        )
    db_session.commit()
    return roadmap


async def test_funnel_tung_xem_ke_ca_khi_rut_hoac_tu_choi(
    client, admin, tutor, requests_factory, profile_factory, db_session, freeze_now
):
    parent, create_request = requests_factory
    profile = profile_factory(tutor)
    for status, viewed in [("Rejected", True), ("Withdrawn", True), ("Rejected", False)]:
        application = seed_application(db_session, profile, create_request(), status)
        if viewed:
            for before, after in [("Pending", "Viewed"), ("Viewed", status)]:
                db_session.add(
                    AuditLog(
                        actor_id=parent.user_id,
                        entity="TutorApplication",
                        entity_id=application.id,
                        from_status=before,
                        to_status=after,
                        action="Update",
                        created_at=freeze_now,
                    )
                )
    db_session.commit()
    response = await client.get(
        ENDPOINT,
        headers=admin.headers,
        params={"fromDate": "2026-11-01", "toDate": "2026-11-30"},
    )
    funnel = response.json()["data"]["funnel"]
    assert (funnel["applications"], funnel["viewed"]) == (3, 2)


def _collect_keys(payload: Any) -> set[str]:
    keys: set[str] = set()
    if isinstance(payload, dict):
        for key, value in payload.items():
            keys.add(key)
            keys.update(_collect_keys(value))
    elif isinstance(payload, list):
        for item in payload:
            keys.update(_collect_keys(item))
    return keys


async def test_dashboard_tra_dung_so_lieu_theo_khoang_ngay_va_ranh_gioi_gio_vn(
    client,
    db_session: Session,
    admin,
    make_account,
    profile_factory,
    requests_factory,
    freeze_now,
):
    """AC-DASH-01, FR-33: Số liệu khớp khoảng ngày VN, queue, phễu, lộ trình, điểm, học phí."""
    del freeze_now
    parent, create_request = requests_factory
    tutor_1 = make_account(2)
    tutor_2 = make_account(2)
    tutor_3 = make_account(2)
    tutor_4 = make_account(2)

    profile_1 = profile_factory(tutor_1, status=TutorProfileStatus.APPROVED, is_default=True)
    # 1 hồ sơ PendingReview, 1 Draft (chỉ PendingReview tính vào queue)
    profile_factory(tutor_2, status=TutorProfileStatus.PENDING_REVIEW, is_default=True)
    profile_factory(tutor_3, status=TutorProfileStatus.DRAFT, is_default=True)
    profile_4 = profile_factory(tutor_4, status=TutorProfileStatus.APPROVED, is_default=True)

    # Xác thực SV: 1 Pending, 1 Verified
    db_session.add_all(
        [
            StudentVerification(
                id=uuid4(),
                tutor_id=tutor_1.user_id,
                university="ĐH Bách Khoa",
                student_code="22520001",
                evidence_file_ref="verify/pending-1.png",
                status=VerificationStatus.PENDING,
                created_at=datetime(2026, 11, 20, 8, 0, tzinfo=timezone.utc),
            ),
            StudentVerification(
                id=uuid4(),
                tutor_id=tutor_2.user_id,
                university="ĐH KHTN",
                student_code="22520002",
                evidence_file_ref="verify/verified-1.png",
                status=VerificationStatus.VERIFIED,
                reviewed_by=admin.user_id,
                reviewed_at=datetime(2026, 11, 21, 8, 0, tzinfo=timezone.utc),
                created_at=datetime(2026, 11, 19, 8, 0, tzinfo=timezone.utc),
            ),
        ]
    )

    # 6 tin tạo trong 01/11..30/11 (giờ VN), gồm 1 tin 23:30 ngày 30/11 VN (16:30 UTC)
    in_range_timestamps = [
        datetime(2026, 11, 1, 2, 0, tzinfo=timezone.utc),
        datetime(2026, 11, 5, 4, 0, tzinfo=timezone.utc),
        datetime(2026, 11, 10, 5, 0, tzinfo=timezone.utc),
        datetime(2026, 11, 15, 6, 0, tzinfo=timezone.utc),
        datetime(2026, 11, 20, 7, 0, tzinfo=timezone.utc),
        datetime(2026, 11, 30, 16, 30, tzinfo=timezone.utc),  # 23:30 VN 30/11
    ]
    requests_in_range: list[TutorRequest] = []
    statuses_for_6 = [
        TutorRequestStatus.HIRED,
        TutorRequestStatus.RECRUITING,
        TutorRequestStatus.RECRUITING,
        TutorRequestStatus.PENDING_REVIEW,
        TutorRequestStatus.CLOSED,
        TutorRequestStatus.RECRUITING,
    ]
    for ts, req_status in zip(in_range_timestamps, statuses_for_6, strict=True):
        requests_in_range.append(
            create_request(
                status=req_status,
                submitted_at=ts,
                created_at=ts,
                updated_at=ts,
            )
        )

    # 1 tin lúc 00:10 ngày 01/12 VN (17:10 UTC ngày 30/11) — ngoài khoảng 01/11..30/11
    req_dec_early = create_request(
        status=TutorRequestStatus.RECRUITING,
        submitted_at=datetime(2026, 11, 30, 17, 10, tzinfo=timezone.utc),
        created_at=datetime(2026, 11, 30, 17, 10, tzinfo=timezone.utc),
        updated_at=datetime(2026, 11, 30, 17, 10, tzinfo=timezone.utc),
    )
    # 1 tin tạo trước khoảng (25/10) đang PendingReview -> chỉ tính vào queue
    create_request(
        status=TutorRequestStatus.PENDING_REVIEW,
        submitted_at=datetime(2026, 10, 25, 8, 0, tzinfo=timezone.utc),
        created_at=datetime(2026, 10, 25, 8, 0, tzinfo=timezone.utc),
        updated_at=datetime(2026, 10, 25, 8, 0, tzinfo=timezone.utc),
    )

    # Audit logs cho requests (một tin duyệt 2 lần trong khoảng vẫn chỉ đếm approved = 1 lần)
    db_session.add_all(
        [
            AuditLog(
                id=uuid4(),
                actor_id=admin.user_id,
                entity="TutorRequest",
                entity_id=requests_in_range[1].id,
                action="Approve",
                from_status=TutorRequestStatus.PENDING_REVIEW,
                to_status=TutorRequestStatus.RECRUITING,
                created_at=datetime(2026, 11, 6, 3, 0, tzinfo=timezone.utc),
            ),
            AuditLog(
                id=uuid4(),
                actor_id=admin.user_id,
                entity="TutorRequest",
                entity_id=requests_in_range[1].id,
                action="Approve",
                from_status=TutorRequestStatus.PENDING_REVIEW,
                to_status=TutorRequestStatus.RECRUITING,
                created_at=datetime(2026, 11, 12, 3, 0, tzinfo=timezone.utc),
            ),
            AuditLog(
                id=uuid4(),
                actor_id=admin.user_id,
                entity="TutorRequest",
                entity_id=requests_in_range[2].id,
                action="Approve",
                from_status=TutorRequestStatus.PENDING_REVIEW,
                to_status=TutorRequestStatus.RECRUITING,
                created_at=datetime(2026, 11, 11, 3, 0, tzinfo=timezone.utc),
            ),
            AuditLog(
                id=uuid4(),
                actor_id=parent.user_id,
                entity="TutorRequest",
                entity_id=requests_in_range[0].id,
                action="Hire",
                from_status=TutorRequestStatus.RECRUITING,
                to_status=TutorRequestStatus.HIRED,
                created_at=datetime(2026, 11, 18, 3, 0, tzinfo=timezone.utc),
            ),
            AuditLog(
                id=uuid4(),
                actor_id=parent.user_id,
                entity="TutorRequest",
                entity_id=requests_in_range[4].id,
                action="Close",
                from_status=TutorRequestStatus.RECRUITING,
                to_status=TutorRequestStatus.CLOSED,
                created_at=datetime(2026, 11, 22, 3, 0, tzinfo=timezone.utc),
            ),
            # Ngoài khoảng (01/12 VN) -> không đếm vào requests trong khoảng
            AuditLog(
                id=uuid4(),
                actor_id=admin.user_id,
                entity="TutorRequest",
                entity_id=req_dec_early.id,
                action="Approve",
                from_status=TutorRequestStatus.PENDING_REVIEW,
                to_status=TutorRequestStatus.RECRUITING,
                created_at=datetime(2026, 11, 30, 17, 15, tzinfo=timezone.utc),
            ),
        ]
    )
    db_session.commit()

    # 10 phiếu ứng tuyển tạo trong khoảng: 3 Pending, 3 Viewed, 1 Rejected, 1 NotHired, 2 Hired
    # Tạo trên các cặp (request, profile) phân biệt để thỏa partial unique index
    extra_requests = [
        create_request(
            status=TutorRequestStatus.RECRUITING,
            submitted_at=datetime(2026, 10, 20, 8, 0, tzinfo=timezone.utc),
            created_at=datetime(2026, 10, 20, 8, 0, tzinfo=timezone.utc),
            updated_at=datetime(2026, 10, 20, 8, 0, tzinfo=timezone.utc),
        )
        for _ in range(5)
    ]
    app_specs = [
        (profile_1, extra_requests[0], TutorApplicationStatus.PENDING),
        (profile_1, extra_requests[1], TutorApplicationStatus.PENDING),
        (profile_1, extra_requests[2], TutorApplicationStatus.PENDING),
        (profile_1, extra_requests[3], TutorApplicationStatus.VIEWED),
        (profile_1, extra_requests[4], TutorApplicationStatus.VIEWED),
        (profile_4, extra_requests[0], TutorApplicationStatus.VIEWED),
        (profile_4, extra_requests[1], TutorApplicationStatus.REJECTED),
        (profile_4, extra_requests[2], TutorApplicationStatus.NOT_HIRED),
        (profile_1, requests_in_range[0], TutorApplicationStatus.HIRED),
        (profile_4, extra_requests[3], TutorApplicationStatus.HIRED),
    ]
    apps_in_range = [
        seed_application(
            db_session,
            prof,
            req,
            app_status,
            created_at=datetime(2026, 11, 12, 8, 0, tzinfo=timezone.utc),
            updated_at=datetime(2026, 11, 13, 8, 0, tzinfo=timezone.utc),
        )
        for prof, req, app_status in app_specs
    ]
    # 1 phiếu tạo ngoài khoảng (01/12 VN) không tính vào funnel
    app_out_range = seed_application(
        db_session,
        profile_4,
        req_dec_early,
        TutorApplicationStatus.HIRED,
        created_at=datetime(2026, 11, 30, 17, 20, tzinfo=timezone.utc),
        updated_at=datetime(2026, 11, 30, 17, 20, tzinfo=timezone.utc),
    )

    # Lộ trình học:
    # - rm_on_track: Active, kế hoạch tuần 1 đã xong -> onTrack
    # - rm_behind: Active, start_date 2026-11-01, tuần 1 chưa xong (<= 07/12) -> behind
    # - rm_ended: Ended, approved_at & ended_at trong tháng 11
    rm_on_track = _seed_roadmap_with_plan(
        db_session,
        tutor_id=tutor_1.user_id,
        parent_id=parent.user_id,
        student_id=requests_in_range[0].student_id,
        subject_id=1,
        application_id=apps_in_range[8].id,
        status="Active",
        start_date=date(2026, 11, 2),
        approved_at=datetime(2026, 11, 14, 5, 0, tzinfo=timezone.utc),
        ended_at=None,
        plan_items=[(1, True, None)],
    )
    rm_behind = _seed_roadmap_with_plan(
        db_session,
        tutor_id=tutor_4.user_id,
        parent_id=parent.user_id,
        student_id=extra_requests[3].student_id,
        subject_id=1,
        application_id=apps_in_range[9].id,
        status="Active",
        start_date=date(2026, 11, 1),
        approved_at=datetime(2026, 10, 29, 5, 0, tzinfo=timezone.utc),  # ngoài khoảng
        ended_at=None,
        plan_items=[
            (1, False, datetime(2026, 11, 23, 2, 0, tzinfo=timezone.utc)),
        ],
    )
    rm_ended = _seed_roadmap_with_plan(
        db_session,
        tutor_id=tutor_4.user_id,
        parent_id=parent.user_id,
        student_id=req_dec_early.student_id,
        subject_id=1,
        application_id=app_out_range.id,
        status="Ended",
        start_date=date(2026, 11, 1),
        approved_at=datetime(2026, 11, 2, 5, 0, tzinfo=timezone.utc),
        ended_at=datetime(2026, 11, 28, 5, 0, tzinfo=timezone.utc),
        plan_items=[(1, True, None)],
    )
    # Lộ trình Draft không tính vào activeNow hay started/ended
    _seed_roadmap_with_plan(
        db_session,
        tutor_id=tutor_4.user_id,
        parent_id=parent.user_id,
        student_id=extra_requests[0].student_id,
        subject_id=1,
        application_id=apps_in_range[6].id,
        status="Draft",
        start_date=date(2026, 11, 1),
        approved_at=None,
        ended_at=None,
        plan_items=[(1, False, None)],
    )

    for hour, status in [
        (14, "Completed"),
        (15, "Cancelled"),
        (16, "PendingConfirm"),
        (17, "Completed"),
    ]:
        # 17:00 UTC đã sang 01/12 giờ Việt Nam.
        start = datetime(2026, 11, 30, hour, tzinfo=timezone.utc)
        db_session.add(
            ClassSession(
                roadmap_id=rm_on_track.id,
                status=status,
                scheduled_start_at=start,
                scheduled_end_at=start + timedelta(minutes=45),
                understanding_level=4,
                taught_content="Ôn tập cuối kỳ",
                recorded_at=start,
                created_at=start,
                updated_at=start,
            )
        )

    # 3 bài kiểm tra trong khoảng (6, 7, 8.5) -> trung bình 7.17; 1 bài ngoài khoảng
    db_session.add_all(
        [
            Assessment(
                id=uuid4(),
                roadmap_id=rm_on_track.id,
                title="Kiểm tra 1",
                test_date=date(2026, 11, 1),
                score=Decimal("6.00"),
                created_at=datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc),
                updated_at=datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc),
            ),
            Assessment(
                id=uuid4(),
                roadmap_id=rm_on_track.id,
                title="Kiểm tra 2",
                test_date=date(2026, 11, 15),
                score=Decimal("7.00"),
                created_at=datetime(2026, 11, 15, 12, 0, tzinfo=timezone.utc),
                updated_at=datetime(2026, 11, 15, 12, 0, tzinfo=timezone.utc),
            ),
            Assessment(
                id=uuid4(),
                roadmap_id=rm_behind.id,
                title="Kiểm tra 3",
                test_date=date(2026, 11, 30),
                score=Decimal("8.50"),
                created_at=datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc),
                updated_at=datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc),
            ),
            Assessment(
                id=uuid4(),
                roadmap_id=rm_on_track.id,
                title="Kiểm tra ngoài khoảng",
                test_date=date(2026, 12, 1),
                score=Decimal("10.00"),
                created_at=datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc),
                updated_at=datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc),
            ),
        ]
    )

    # Học phí kỳ 2026-11-01: 2 Paid (800k, 1000k), 1 Overdue (600k), và 1 kỳ 2026-10-01 ngoài khoảng
    db_session.add_all(
        [
            TuitionInvoice(
                id=uuid4(),
                roadmap_id=rm_on_track.id,
                period_month=date(2026, 11, 1),
                session_count=4,
                amount=800_000,
                due_date=date(2026, 12, 7),
                status="Paid",
                created_at=datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc),
                updated_at=datetime(2026, 12, 2, 0, 0, tzinfo=timezone.utc),
            ),
            TuitionInvoice(
                id=uuid4(),
                roadmap_id=rm_behind.id,
                period_month=date(2026, 11, 1),
                session_count=5,
                amount=1_000_000,
                due_date=date(2026, 12, 7),
                status="Paid",
                created_at=datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc),
                updated_at=datetime(2026, 12, 3, 0, 0, tzinfo=timezone.utc),
            ),
            TuitionInvoice(
                id=uuid4(),
                roadmap_id=rm_ended.id,
                period_month=date(2026, 11, 1),
                session_count=3,
                amount=600_000,
                due_date=date(2026, 12, 7),
                status="Overdue",
                created_at=datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc),
                updated_at=datetime(2026, 12, 8, 0, 0, tzinfo=timezone.utc),
            ),
            TuitionInvoice(
                id=uuid4(),
                roadmap_id=rm_on_track.id,
                period_month=date(2026, 10, 1),
                session_count=2,
                amount=400_000,
                due_date=date(2026, 11, 7),
                status="Paid",
                created_at=datetime(2026, 11, 1, 0, 0, tzinfo=timezone.utc),
                updated_at=datetime(2026, 11, 2, 0, 0, tzinfo=timezone.utc),
            ),
        ]
    )

    # Báo cáo vi phạm, chế tài và cờ uy tín
    vr_submitted = ViolationReport(
        id=uuid4(),
        reporter_id=parent.user_id,
        reported_user_id=tutor_1.user_id,
        application_id=apps_in_range[0].id,
        category=ViolationCategory.FRAUD,
        description="Báo cáo hành vi gian lận trong quá trình trao đổi.",
        status=ViolationReportStatus.SUBMITTED,
        created_at=datetime(2026, 11, 10, 5, 0, tzinfo=timezone.utc),
        updated_at=datetime(2026, 11, 10, 5, 0, tzinfo=timezone.utc),
    )
    vr_need_evidence = ViolationReport(
        id=uuid4(),
        reporter_id=parent.user_id,
        reported_user_id=tutor_1.user_id,
        application_id=apps_in_range[1].id,
        category=ViolationCategory.NO_SHOW,
        description="Gia sư vắng buổi học đã hẹn không báo trước.",
        status=ViolationReportStatus.NEED_MORE_EVIDENCE,
        evidence_request="Vui lòng gửi thêm ảnh tin nhắn xác nhận lịch.",
        created_at=datetime(2026, 11, 11, 5, 0, tzinfo=timezone.utc),
        updated_at=datetime(2026, 11, 12, 5, 0, tzinfo=timezone.utc),
    )
    vr_resolved_1 = ViolationReport(
        id=uuid4(),
        reporter_id=parent.user_id,
        reported_user_id=tutor_4.user_id,
        application_id=apps_in_range[5].id,
        category=ViolationCategory.PAYMENT,
        description="Thu thêm phụ phí không đúng thỏa thuận ban đầu.",
        status=ViolationReportStatus.RESOLVED,
        resolution="Cảnh cáo lần 1.",
        handled_by=admin.user_id,
        created_at=datetime(2026, 10, 20, 5, 0, tzinfo=timezone.utc),  # tạo ngoài khoảng
        updated_at=datetime(2026, 11, 14, 5, 0, tzinfo=timezone.utc),
        resolved_at=datetime(2026, 11, 14, 5, 0, tzinfo=timezone.utc),  # xử lý trong khoảng
    )
    vr_resolved_2 = ViolationReport(
        id=uuid4(),
        reporter_id=parent.user_id,
        reported_user_id=tutor_4.user_id,
        application_id=apps_in_range[6].id,
        category=ViolationCategory.HARASSMENT,
        description="Tin nhắn thiếu tôn trọng phụ huynh trong quá trình trao đổi.",
        status=ViolationReportStatus.RESOLVED,
        resolution="Khóa tính năng 30 ngày.",
        handled_by=admin.user_id,
        created_at=datetime(2026, 11, 15, 5, 0, tzinfo=timezone.utc),
        updated_at=datetime(2026, 11, 16, 5, 0, tzinfo=timezone.utc),
        resolved_at=datetime(2026, 11, 16, 5, 0, tzinfo=timezone.utc),
    )
    vr_dismissed = ViolationReport(
        id=uuid4(),
        reporter_id=parent.user_id,
        reported_user_id=tutor_4.user_id,
        application_id=apps_in_range[7].id,
        category=ViolationCategory.OTHER,
        description="Báo cáo nhầm do hiểu lầm lịch dạy thử.",
        status=ViolationReportStatus.DISMISSED,
        resolution="Không đủ căn cứ vi phạm.",
        handled_by=admin.user_id,
        created_at=datetime(2026, 11, 18, 5, 0, tzinfo=timezone.utc),
        updated_at=datetime(2026, 11, 19, 5, 0, tzinfo=timezone.utc),
        resolved_at=datetime(2026, 11, 19, 5, 0, tzinfo=timezone.utc),
    )
    db_session.add_all(
        [vr_submitted, vr_need_evidence, vr_resolved_1, vr_resolved_2, vr_dismissed]
    )
    db_session.flush()

    db_session.add_all(
        [
            AccountSanction(
                id=uuid4(),
                user_id=tutor_4.user_id,
                report_id=vr_resolved_1.id,
                type=SanctionType.WARNING,
                locked_until=None,
                reason="Cảnh cáo lần 1.",
                created_by=admin.user_id,
                created_at=datetime(2026, 11, 14, 5, 0, tzinfo=timezone.utc),
            ),
            AccountSanction(
                id=uuid4(),
                user_id=tutor_4.user_id,
                report_id=vr_resolved_2.id,
                type=SanctionType.FEATURE_LOCK,
                locked_until=datetime(2026, 12, 16, 5, 0, tzinfo=timezone.utc),
                reason="Khóa tính năng 30 ngày.",
                created_by=admin.user_id,
                created_at=datetime(2026, 11, 16, 5, 0, tzinfo=timezone.utc),
            ),
            # Chế tài ngoài khoảng không được đếm
            AccountSanction(
                id=uuid4(),
                user_id=tutor_1.user_id,
                report_id=vr_dismissed.id,
                type=SanctionType.PERMANENT_BAN,
                locked_until=None,
                reason="Ngoài khoảng thời gian lọc.",
                created_by=admin.user_id,
                created_at=datetime(2026, 12, 2, 5, 0, tzinfo=timezone.utc),
            ),
        ]
    )

    # Cờ cảnh báo: 2 chưa xử lý (1 LowRating, 1 FraudReport), 1 đã xử lý
    db_session.add_all(
        [
            ReputationFlag(
                id=uuid4(),
                tutor_id=tutor_1.user_id,
                kind=ReputationFlagKind.LOW_RATING,
                reason="3/6 đánh giá 1 sao (50,0%).",
                report_id=None,
                created_at=datetime(2026, 11, 20, 5, 0, tzinfo=timezone.utc),
            ),
            ReputationFlag(
                id=uuid4(),
                tutor_id=tutor_1.user_id,
                kind=ReputationFlagKind.FRAUD_REPORT,
                reason="Có báo cáo vi phạm loại Fraud.",
                report_id=vr_submitted.id,
                created_at=datetime(2026, 11, 10, 5, 0, tzinfo=timezone.utc),
            ),
            ReputationFlag(
                id=uuid4(),
                tutor_id=tutor_4.user_id,
                kind=ReputationFlagKind.LOW_RATING,
                reason="Đã xem xét và xử lý.",
                report_id=None,
                created_at=datetime(2026, 11, 1, 5, 0, tzinfo=timezone.utc),
                handled_at=datetime(2026, 11, 2, 5, 0, tzinfo=timezone.utc),
                handled_by=admin.user_id,
                handling_note="Đã nhắc nhở gia sư.",
            ),
        ]
    )
    db_session.commit()

    response = await client.get(
        f"{ENDPOINT}?fromDate=2026-11-01&toDate=2026-11-30",
        headers=admin.headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]

    assert data["fromDate"] == "2026-11-01"
    assert data["toDate"] == "2026-11-30"
    assert data["generatedAtUtc"] == "2026-12-07T02:15:00Z"

    # queue (hiện tại): 1 PendingReview profile, 2 PendingReview request,
    # 1 Pending verification, 2 open violation reports, 2 open reputation flags
    assert data["queue"] == {
        "pendingProfiles": 1,
        "pendingRequests": 2,
        "pendingVerifications": 1,
        "openViolationReports": 2,
        "openReputationFlags": 2,
    }
    assert data["requests"] == {
        "created": 6,
        "approved": 2,
        "hired": 1,
        "closed": 1,
        "recruitingNow": 9,  # 3 in-range + req_dec_early + 5 extra_requests
    }
    assert data["funnel"] == {
        "applications": 10,
        "viewed": 6,
        "trialInvited": 3,
        "hired": 2,
    }
    assert data["sessions"] == {
        "total": 3,
        "completed": 1,
        "scheduled": 0,
        "cancelled": 1,
        "pendingConfirm": 1,
        "disputed": 0,
        "averageUnderstanding": 4,
        "completionPercent": 33.33,
    }
    assert data["roadmaps"] == {
        "activeNow": 2,
        "onTrack": 1,
        "behind": 1,
        "startedInRange": 2,
        "endedInRange": 1,
    }
    assert data["assessments"] == {
        "count": 3,
        "averageScore": 7.17,
    }
    assert data["tuition"] == {
        "invoiceCount": 3,
        "invoicedAmount": 2_400_000,
        "paidAmount": 1_800_000,
        "overdueCount": 1,
        "overdueAmount": 600_000,
    }
    assert data["violations"] == {
        "reportsCreated": 4,
        "resolved": 2,
        "dismissed": 1,
        "sanctions": {
            "Warning": 1,
            "FeatureLock": 1,
            "PermanentBan": 0,
        },
    }


async def test_dashboard_tuition_loc_theo_thang_cua_khoang_ngay(
    client,
    db_session: Session,
    admin,
    make_account,
    profile_factory,
    requests_factory,
    freeze_now,
):
    """AC-DASH-01, FR-33: Lọc kỳ học phí theo tháng đầu kỳ giao với khoảng ngày chọn."""
    del freeze_now
    parent, create_request = requests_factory
    tutor = make_account(2)
    profile = profile_factory(tutor, status=TutorProfileStatus.APPROVED, is_default=True)
    req = create_request(status=TutorRequestStatus.HIRED)
    app_row = seed_application(db_session, profile, req, TutorApplicationStatus.HIRED)
    roadmap = _seed_roadmap_with_plan(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        student_id=req.student_id,
        subject_id=1,
        application_id=app_row.id,
        status="Active",
        start_date=date(2026, 10, 1),
        approved_at=datetime(2026, 10, 1, 8, 0, tzinfo=timezone.utc),
        ended_at=None,
        plan_items=[(1, True, None)],
    )
    db_session.add_all(
        [
            TuitionInvoice(
                id=uuid4(),
                roadmap_id=roadmap.id,
                period_month=date(2026, 10, 1),
                session_count=2,
                amount=400_000,
                due_date=date(2026, 11, 7),
                status="Paid",
                created_at=datetime(2026, 11, 1, 0, 0, tzinfo=timezone.utc),
                updated_at=datetime(2026, 11, 2, 0, 0, tzinfo=timezone.utc),
            ),
            TuitionInvoice(
                id=uuid4(),
                roadmap_id=roadmap.id,
                period_month=date(2026, 11, 1),
                session_count=4,
                amount=800_000,
                due_date=date(2026, 12, 7),
                status="Overdue",
                created_at=datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc),
                updated_at=datetime(2026, 12, 8, 0, 0, tzinfo=timezone.utc),
            ),
        ]
    )
    db_session.commit()

    # Khoảng giữa tháng 11 (10/11..20/11) vẫn lấy kỳ tháng 11, không lấy kỳ tháng 10
    mid_month_resp = await client.get(
        f"{ENDPOINT}?fromDate=2026-11-10&toDate=2026-11-20",
        headers=admin.headers,
    )
    assert mid_month_resp.status_code == 200
    assert mid_month_resp.json()["data"]["tuition"] == {
        "invoiceCount": 1,
        "invoicedAmount": 800_000,
        "paidAmount": 0,
        "overdueCount": 1,
        "overdueAmount": 800_000,
    }

    # Mặc định 30 ngày gần nhất (08/11..07/12) cũng tính kỳ tháng 11 và bỏ kỳ tháng 10
    default_resp = await client.get(ENDPOINT, headers=admin.headers)
    assert default_resp.status_code == 200
    assert default_resp.json()["data"]["tuition"]["invoiceCount"] == 1
    assert default_resp.json()["data"]["tuition"]["invoicedAmount"] == 800_000


async def test_dashboard_mac_dinh_30_ngay_va_khoang_khong_co_du_lieu(
    client,
    admin,
    make_account,
    profile_factory,
    freeze_now,
):
    """AC-DASH-02, FR-33: Không tham số mặc định 30 ngày VN; khoảng rỗng 366 ngày trả các số 0."""
    del freeze_now
    tutor = make_account(2)
    profile_factory(tutor, status=TutorProfileStatus.PENDING_REVIEW, is_default=True)

    # (a) Không truyền tham số -> 2026-11-08 .. 2026-12-07
    default_resp = await client.get(ENDPOINT, headers=admin.headers)
    assert default_resp.status_code == 200, default_resp.text
    default_data = default_resp.json()["data"]
    assert default_data["fromDate"] == "2026-11-08"
    assert default_data["toDate"] == "2026-12-07"
    assert default_data["generatedAtUtc"] == "2026-12-07T02:15:00Z"

    # (b) Năm nhuận 2020 = đúng biên 366 ngày, không có dữ liệu
    empty_resp = await client.get(
        f"{ENDPOINT}?fromDate=2020-01-01&toDate=2020-12-31",
        headers=admin.headers,
    )
    assert empty_resp.status_code == 200, empty_resp.text
    empty_data = empty_resp.json()["data"]
    assert empty_data["queue"]["pendingProfiles"] == 1
    assert empty_data["requests"] == {
        "created": 0,
        "approved": 0,
        "hired": 0,
        "closed": 0,
        "recruitingNow": 0,
    }
    assert empty_data["sessions"]["total"] == 0
    assert empty_data["sessions"]["completionPercent"] is None
    assert empty_data["funnel"] == {
        "applications": 0,
        "viewed": 0,
        "trialInvited": 0,
        "hired": 0,
    }
    assert empty_data["roadmaps"] == {
        "activeNow": 0,
        "onTrack": 0,
        "behind": 0,
        "startedInRange": 0,
        "endedInRange": 0,
    }
    assert empty_data["assessments"] == {"count": 0, "averageScore": None}
    assert empty_data["tuition"] == {
        "invoiceCount": 0,
        "invoicedAmount": 0,
        "paidAmount": 0,
        "overdueCount": 0,
        "overdueAmount": 0,
    }
    assert empty_data["violations"] == {
        "reportsCreated": 0,
        "resolved": 0,
        "dismissed": 0,
        "sanctions": {"Warning": 0, "FeatureLock": 0, "PermanentBan": 0},
    }


async def test_dashboard_bo_loc_ngay_khong_hop_le_tra_400(client, admin, freeze_now):
    """AC-DASH-02, FR-33, NFR-06: Lọc ngày thiếu, ngược, quá 366 ngày, quá hôm nay -> 400."""
    del freeze_now
    cases = [
        ("fromDate=2026-11-01", "Cần chọn cả ngày bắt đầu và ngày kết thúc."),
        ("toDate=2026-11-30", "Cần chọn cả ngày bắt đầu và ngày kết thúc."),
        ("fromDate=2026-12-05&toDate=2026-12-01", "Ngày bắt đầu không được sau ngày kết thúc."),
        ("fromDate=2025-01-01&toDate=2026-12-07", "Khoảng thời gian tối đa 366 ngày."),
        # Biên vượt 1 ngày: 2025-12-06 .. 2026-12-07 là 367 ngày
        ("fromDate=2025-12-06&toDate=2026-12-07", "Khoảng thời gian tối đa 366 ngày."),
        ("fromDate=2026-12-01&toDate=2026-12-08", "Ngày kết thúc không được sau hôm nay."),
        ("fromDate=2026-13-01", "Ngày bắt đầu không đúng định dạng yyyy-MM-dd."),
        ("fromDate=2026-02-30&toDate=2026-03-01", "Ngày bắt đầu không đúng định dạng yyyy-MM-dd."),
        ("fromDate=0001-01-01&toDate=0001-01-01", "Ngày bắt đầu không đúng định dạng yyyy-MM-dd."),
        ("fromDate=2026-11-01&toDate=invalid", "Ngày kết thúc không đúng định dạng yyyy-MM-dd."),
    ]
    for query_string, expected_message in cases:
        response = await client.get(f"{ENDPOINT}?{query_string}", headers=admin.headers)
        assert response.status_code == 400, f"{query_string}: {response.text}"
        body = response.json()
        assert body["success"] is False
        assert body["message"] == expected_message

    # Đúng biên 366 ngày kết thúc vào hôm nay (2025-12-07 .. 2026-12-07) -> 200
    boundary_ok = await client.get(
        f"{ENDPOINT}?fromDate=2025-12-07&toDate=2026-12-07",
        headers=admin.headers,
    )
    assert boundary_ok.status_code == 200, boundary_ok.text


async def test_dashboard_phan_quyen_khong_lo_pii_va_chi_doc(
    client,
    db_session: Session,
    admin,
    make_account,
    add_user,
    make_token,
    freeze_now,
):
    """AC-DASH-03, FR-33, BR-SCOPE-04, CC-01, D11, NFR-02: Chỉ Admin, không PII, không ghi DB."""
    del freeze_now
    tutor = make_account(2)
    parent = make_account(3)

    locked_auth_id = uuid4()
    add_user(auth_user_id=locked_auth_id, role_id=1, is_active=False)
    locked_headers = {"Authorization": f"Bearer {make_token(locked_auth_id)}"}

    assert (await client.get(ENDPOINT)).status_code == 401
    assert (await client.get(ENDPOINT, headers=locked_headers)).status_code == 401
    assert (await client.get(ENDPOINT, headers=tutor.headers)).status_code == 403
    assert (await client.get(ENDPOINT, headers=parent.headers)).status_code == 403

    before_counts = (
        db_session.scalar(select(func.count(AuditLog.id))) or 0,
        db_session.scalar(select(func.count(Notification.id))) or 0,
        db_session.scalar(select(func.count(TutorRequest.id))) or 0,
        db_session.scalar(select(func.count(ViolationReport.id))) or 0,
    )

    response = await client.get(ENDPOINT, headers=admin.headers)
    assert response.status_code == 200, response.text
    payload = response.json()
    data = payload["data"]

    expected_keys = {
        "fromDate",
        "toDate",
        "generatedAtUtc",
        "queue",
        "pendingProfiles",
        "pendingRequests",
        "pendingVerifications",
        "openViolationReports",
        "openReputationFlags",
        "requests",
        "created",
        "approved",
        "hired",
        "closed",
        "recruitingNow",
        "funnel",
        "applications",
        "viewed",
        "trialInvited",
        "sessions",
        "total",
        "scheduled",
        "pendingConfirm",
        "disputed",
        "cancelled",
        "completed",
        "averageUnderstanding",
        "completionPercent",
        "roadmaps",
        "activeNow",
        "onTrack",
        "behind",
        "startedInRange",
        "endedInRange",
        "assessments",
        "count",
        "averageScore",
        "tuition",
        "invoiceCount",
        "invoicedAmount",
        "paidAmount",
        "overdueCount",
        "overdueAmount",
        "violations",
        "reportsCreated",
        "resolved",
        "dismissed",
        "sanctions",
        "Warning",
        "FeatureLock",
        "PermanentBan",
    }
    assert _collect_keys(data) == expected_keys

    serialized = response.text
    for user in db_session.scalars(select(User)).all():
        assert str(user.id) not in serialized
        assert user.login_identifier not in serialized
        assert user.full_name not in serialized
    assert "0912345678" not in serialized
    assert "0987654321" not in serialized

    after_counts = (
        db_session.scalar(select(func.count(AuditLog.id))) or 0,
        db_session.scalar(select(func.count(Notification.id))) or 0,
        db_session.scalar(select(func.count(TutorRequest.id))) or 0,
        db_session.scalar(select(func.count(ViolationReport.id))) or 0,
    )
    assert after_counts == before_counts
