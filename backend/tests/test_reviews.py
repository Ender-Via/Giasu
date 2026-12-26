from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import VIETNAM_TIMEZONE
from app.core.constants import NotificationType, ReputationFlagKind, ViolationCategory
from app.core.email_sender import LoggingEmailSender
from app.core.file_storage import get_file_storage
from app.db.models import (
    AuditLog,
    ClassSession,
    LearningRoadmap,
    Notification,
    Parent,
    ReputationFlag,
    Review,
    Student,
    Tutor,
    TutorProfile,
    TutorRequest,
    User,
    ViolationReport,
    WorkerJobState,
)
from app.repositories.audit_logs import AuditLogRepository
from app.repositories.notifications import NotificationRepository
from app.repositories.reputation import ReputationRepository
from app.repositories.reputation_flags import ReputationFlagRepository
from app.repositories.reviews import ReviewRepository
from app.schemas.reviews import CreateReviewRequest
from app.services.audit_logs import AuditLogService
from app.services.errors import ConflictError
from app.services.notifications import NotificationService
from app.services.reputation import REPUTATION_JOB_NAME, ReputationService, compute_reputation_score
from app.services.reputation_flags import ReputationFlagService
from app.services.reviews import ReviewService
from app.worker.jobs import (
    HOURLY_INTERVAL_SECONDS,
    build_default_jobs,
    run_reputation_recalculation_job,
)
from app.worker.runner import run_due_jobs
from tests.test_tutor_recruitment import profile_factory as profile_factory
from tests.test_tutor_recruitment import requests_factory as requests_factory
from tests.test_tutor_recruitment import seed_application

pytestmark = pytest.mark.anyio

NOW = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)
ROADMAPS = "/api/learning-roadmaps"
REVIEWS = "/api/reviews"
REPUTATION_ME = "/api/reputation/me"
FLAGS = "/api/reputation-flags"


@pytest.fixture
def admin(make_account):
    return make_account(1)


def _seed_roadmap(
    db_session: Session,
    *,
    tutor,
    profile_factory,
    requests_factory,
    status: str = "Active",
    completed_sessions: int = 0,
    pending_sessions: int = 0,
    cancelled_sessions: int = 0,
    disputed_sessions: int = 0,
) -> tuple[LearningRoadmap, object, object]:
    parent, create_request = requests_factory
    profile = db_session.scalar(
        select(TutorProfile).where(TutorProfile.tutor_id == tutor.user_id)
    )
    if profile is None:
        profile = profile_factory(tutor)
    request = create_request(status="Hired")
    application = seed_application(db_session, profile, request, "Hired")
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
        start_date=date(2026, 11, 2),
        end_date=None,
        status=status,
        parent_feedback=None,
        submitted_at=NOW - timedelta(days=30),
        approved_at=NOW - timedelta(days=29) if status in ("Active", "Ended") else None,
        created_at=NOW - timedelta(days=31),
        updated_at=NOW - timedelta(days=1),
    )
    db_session.add(roadmap)
    db_session.flush()

    offset = 0
    for session_status, count in (
        ("Completed", completed_sessions),
        ("PendingConfirm", pending_sessions),
        ("Cancelled", cancelled_sessions),
        ("Disputed", disputed_sessions),
    ):
        for _ in range(count):
            offset += 1
            start_at = NOW - timedelta(days=offset)
            db_session.add(
                ClassSession(
                    id=uuid4(),
                    roadmap_id=roadmap.id,
                    scheduled_start_at=start_at,
                    scheduled_end_at=start_at + timedelta(hours=1, minutes=30),
                    status=session_status,
                    taught_content="Nội dung buổi học." if session_status != "Cancelled" else None,
                    understanding_level=4 if session_status != "Cancelled" else None,
                    recorded_at=start_at + timedelta(hours=2)
                    if session_status != "Cancelled"
                    else None,
                    confirmed_at=start_at + timedelta(hours=3)
                    if session_status == "Completed"
                    else None,
                    created_at=start_at - timedelta(days=1),
                    updated_at=start_at + timedelta(hours=3),
                )
            )
    db_session.commit()
    return roadmap, parent, application


def _seed_roadmap_for_parent(
    db_session: Session,
    *,
    tutor,
    parent,
    profile_factory,
    completed_sessions: int = 1,
) -> LearningRoadmap:
    profile = db_session.scalar(
        select(TutorProfile).where(TutorProfile.tutor_id == tutor.user_id)
    )
    if profile is None:
        profile = profile_factory(tutor)
    student = Student(
        id=uuid4(),
        parent_id=parent.user_id,
        full_name="Học sinh Kiểm thử Riêng",
        grade_level=11,
        created_at=NOW - timedelta(days=40),
    )
    db_session.add(student)
    db_session.flush()
    request = TutorRequest(
        id=uuid4(),
        parent_id=parent.user_id,
        student_id=student.id,
        subject_id=1,
        title="Tin Toán lớp 11",
        education_level="UpperSecondary",
        teaching_mode="Offline",
        province="TP. Hồ Chí Minh",
        ward="Phường Bến Thành",
        address="Địa chỉ riêng của phụ huynh",
        sessions_per_week=2,
        min_fee=150_000,
        max_fee=250_000,
        requirements="Muốn học hai buổi một tuần.",
        status="Hired",
        submitted_at=NOW - timedelta(days=35),
        reviewed_at=NOW - timedelta(days=34),
        created_at=NOW - timedelta(days=35),
        updated_at=NOW - timedelta(days=34),
    )
    db_session.add(request)
    db_session.flush()
    application = seed_application(db_session, profile, request, "Hired")
    roadmap = LearningRoadmap(
        id=uuid4(),
        application_id=application.id,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        student_id=student.id,
        subject_id=1,
        goal="Đạt 8.5 điểm Toán học kỳ 1.",
        schedule_slots=[{"dayOfWeek": 2, "startTime": "19:00", "endTime": "20:30"}],
        schedule_note=None,
        fee_per_session=200_000,
        start_date=date(2026, 11, 2),
        end_date=None,
        status="Active",
        parent_feedback=None,
        submitted_at=NOW - timedelta(days=30),
        approved_at=NOW - timedelta(days=29),
        created_at=NOW - timedelta(days=31),
        updated_at=NOW - timedelta(days=1),
    )
    db_session.add(roadmap)
    db_session.flush()
    for idx in range(1, completed_sessions + 1):
        start_at = NOW - timedelta(days=idx)
        db_session.add(
            ClassSession(
                id=uuid4(),
                roadmap_id=roadmap.id,
                scheduled_start_at=start_at,
                scheduled_end_at=start_at + timedelta(hours=1, minutes=30),
                status="Completed",
                taught_content="Nội dung buổi học.",
                understanding_level=4,
                recorded_at=start_at + timedelta(hours=2),
                confirmed_at=start_at + timedelta(hours=3),
                created_at=start_at - timedelta(days=1),
                updated_at=start_at + timedelta(hours=3),
            )
        )
    db_session.commit()
    return roadmap


async def test_ac_review_01_hai_ben_danh_gia_lan_nhau(  # AC-REVIEW-01, FR-27, BR-19, D29
    client, db_session, tutor, profile_factory, requests_factory
) -> None:
    roadmap, parent, _ = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="Active",
        completed_sessions=1,
    )

    before = await client.get(f"{ROADMAPS}/{roadmap.id}/reviews", headers=parent.headers)
    assert before.status_code == 200, before.text
    assert before.json()["data"] == {"canReview": True, "myReview": None, "receivedReview": None}

    parent_resp = await client.post(
        f"{ROADMAPS}/{roadmap.id}/reviews",
        headers=parent.headers,
        json={"stars": 4, "comment": "  Dạy dễ hiểu  ", "reviewerId": str(tutor.user_id)},
    )
    assert parent_resp.status_code == 201, parent_resp.text
    parent_review = parent_resp.json()["data"]
    assert parent_review["stars"] == 4
    assert parent_review["comment"] == "Dạy dễ hiểu"

    stored_parent_review = db_session.get(Review, UUID(parent_review["id"]))
    assert stored_parent_review is not None
    assert stored_parent_review.reviewer_id == parent.user_id
    assert stored_parent_review.reviewee_id == tutor.user_id

    tutor_resp = await client.post(
        f"{ROADMAPS}/{roadmap.id}/reviews",
        headers=tutor.headers,
        json={"stars": 5, "comment": "   "},
    )
    assert tutor_resp.status_code == 201, tutor_resp.text
    assert tutor_resp.json()["data"]["comment"] is None

    after_parent = await client.get(f"{ROADMAPS}/{roadmap.id}/reviews", headers=parent.headers)
    after_data = after_parent.json()["data"]
    assert after_data["canReview"] is False
    assert after_data["myReview"]["stars"] == 4
    assert after_data["receivedReview"]["stars"] == 5

    notifications = list(db_session.scalars(select(Notification)))
    assert sorted((n.recipient_id, n.type) for n in notifications) == sorted(
        [
            (tutor.user_id, NotificationType.ROADMAP),
            (parent.user_id, NotificationType.ROADMAP),
        ]
    )
    logs = list(db_session.scalars(select(AuditLog).where(AuditLog.entity == "Review")))
    assert len(logs) == 2


async def test_ac_review_02_chua_du_dieu_kien_hoac_danh_gia_lan_hai(  # AC-REVIEW-02, BR-19, NFR-03
    client, db_session, tutor, profile_factory, requests_factory, make_account
) -> None:
    l1, parent, _ = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="Active",
        pending_sessions=1,
    )
    tutor2 = make_account(2)
    l2, _, _ = _seed_roadmap(
        db_session,
        tutor=tutor2,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="PendingParent",
        completed_sessions=1,
    )
    tutor3 = make_account(2)
    l3, _, _ = _seed_roadmap(
        db_session,
        tutor=tutor3,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="Ended",
        completed_sessions=1,
    )

    view_l1 = await client.get(f"{ROADMAPS}/{l1.id}/reviews", headers=parent.headers)
    assert view_l1.json()["data"]["canReview"] is False

    for target in (l1, l2):
        res = await client.post(
            f"{ROADMAPS}/{target.id}/reviews",
            headers=parent.headers,
            json={"stars": 5, "comment": "Tốt"},
        )
        assert (res.status_code, res.json()["message"]) == (
            409,
            "Lộ trình chưa có buổi học hoàn thành nên chưa đánh giá được.",
        )

    first = await client.post(
        f"{ROADMAPS}/{l3.id}/reviews",
        headers=parent.headers,
        json={"stars": 5},
    )
    assert first.status_code == 201
    dup = await client.post(
        f"{ROADMAPS}/{l3.id}/reviews",
        headers=parent.headers,
        json={"stars": 4},
    )
    assert (dup.status_code, dup.json()["message"]) == (409, "Bạn đã đánh giá lộ trình này.")

    if db_session.bind.dialect.name == "postgresql":
        tutor4 = make_account(2)
        l4, _, _ = _seed_roadmap(
            db_session,
            tutor=tutor4,
            profile_factory=profile_factory,
            requests_factory=requests_factory,
            status="Active",
            completed_sessions=1,
        )
        barrier = Barrier(2, timeout=5)

        def submit_concurrent() -> int:
            with Session(db_session.bind, autoflush=False, expire_on_commit=False) as session:
                notifications = NotificationService(
                    NotificationRepository(session), LoggingEmailSender()
                )
                audit = AuditLogService(AuditLogRepository(session))
                rep_service = ReputationService(ReputationRepository(session))
                flag_service = ReputationFlagService(
                    ReputationFlagRepository(session), audit, notifications
                )
                svc = ReviewService(
                    ReviewRepository(session), rep_service, flag_service, audit, notifications
                )
                barrier.wait()
                try:
                    svc.create_review(
                        parent.user_id,
                        l4.id,
                        CreateReviewRequest(stars=5, comment="Rất tốt"),
                        reviewer_name="Phụ huynh",
                    )
                    return 201
                except ConflictError:
                    return 409

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(submit_concurrent) for _ in range(2)]
            statuses = sorted(f.result(timeout=10) for f in futures)
        assert statuses == [201, 409]
        assert len(list(db_session.scalars(select(Review).where(Review.roadmap_id == l4.id)))) == 1


async def test_ac_review_03_du_lieu_sai_va_pham_vi(  # AC-REVIEW-03, BR-SCOPE-02/03, NFR-02
    client, db_session, tutor, other_tutor, admin, profile_factory, requests_factory
) -> None:
    roadmap, parent, _ = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="Active",
        completed_sessions=1,
    )

    for invalid_payload in (
        {"stars": 0},
        {"stars": 6},
        {"stars": 4.5},
        {"stars": 5, "comment": "A" * 1001},
    ):
        res = await client.post(
            f"{ROADMAPS}/{roadmap.id}/reviews",
            headers=parent.headers,
            json=invalid_payload,
        )
        assert res.status_code == 400
        assert res.json()["errors"]

    outsider = await client.post(
        f"{ROADMAPS}/{roadmap.id}/reviews",
        headers=other_tutor.headers,
        json={"stars": 5},
    )
    assert (outsider.status_code, outsider.json()["message"]) == (404, "Không tìm thấy lộ trình.")

    admin_view = await client.get(f"{ROADMAPS}/{roadmap.id}/reviews", headers=admin.headers)
    assert admin_view.status_code == 403
    assert db_session.scalar(select(Review)) is None


async def test_ac_review_04_phan_hoi_dung_mot_lan(  # AC-REVIEW-04, FR-27, CC-05
    client, db_session, tutor, profile_factory, requests_factory, make_account
) -> None:
    roadmap, parent, _ = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="Active",
        completed_sessions=1,
    )
    created = await client.post(
        f"{ROADMAPS}/{roadmap.id}/reviews",
        headers=parent.headers,
        json={"stars": 4, "comment": "Rất nhiệt tình"},
    )
    review_id = created.json()["data"]["id"]

    own_reply = await client.post(
        f"{REVIEWS}/{review_id}/reply",
        headers=parent.headers,
        json={"reply": "Tự trả lời"},
    )
    assert (own_reply.status_code, own_reply.json()["message"]) == (
        403,
        "Bạn không thể phản hồi đánh giá của chính mình.",
    )

    empty_reply = await client.post(
        f"{REVIEWS}/{review_id}/reply",
        headers=tutor.headers,
        json={"reply": "   "},
    )
    assert empty_reply.status_code == 400

    ok_reply = await client.post(
        f"{REVIEWS}/{review_id}/reply",
        headers=tutor.headers,
        json={"reply": "  Cảm ơn phụ huynh đã tin tưởng!  "},
    )
    assert ok_reply.status_code == 200, ok_reply.text
    reply_data = ok_reply.json()["data"]
    assert reply_data["reply"] == "Cảm ơn phụ huynh đã tin tưởng!"
    assert reply_data["repliedAtUtc"] is not None

    dup_reply = await client.post(
        f"{REVIEWS}/{review_id}/reply",
        headers=tutor.headers,
        json={"reply": "Phản hồi thêm"},
    )
    assert (dup_reply.status_code, dup_reply.json()["message"]) == (
        409,
        "Đánh giá này đã được phản hồi.",
    )

    outsider_parent = make_account(3)
    outsider_res = await client.post(
        f"{REVIEWS}/{review_id}/reply",
        headers=outsider_parent.headers,
        json={"reply": "Ngoài lộ trình"},
    )
    assert (outsider_res.status_code, outsider_res.json()["message"]) == (
        404,
        "Không tìm thấy đánh giá.",
    )

    # Không có endpoint sửa hoặc xóa đánh giá (CC-05).
    put_res = await client.put(f"{REVIEWS}/{review_id}", headers=parent.headers, json={})
    del_res = await client.delete(f"{REVIEWS}/{review_id}", headers=parent.headers)
    assert put_res.status_code in (404, 405)
    assert del_res.status_code in (404, 405)


async def test_d29_nhan_xet_va_phan_hoi_dung_gioi_han(  # AC-REVIEW-03, AC-REVIEW-04, D29
    client, db_session, tutor, profile_factory, requests_factory
) -> None:
    roadmap, parent, _ = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        completed_sessions=1,
    )
    comment = "ắ" * 1000
    review = await client.post(
        f"{ROADMAPS}/{roadmap.id}/reviews",
        headers=parent.headers,
        json={"stars": 1, "comment": f" {comment} "},
    )
    assert review.status_code == 201, review.text
    review_data = review.json()["data"]
    assert review_data["stars"] == 1
    assert review_data["comment"] == comment
    review_id = UUID(review_data["id"])

    reply_url = f"{REVIEWS}/{review_id}/reply"
    oversized = await client.post(reply_url, headers=tutor.headers, json={"reply": "ế" * 1001})
    assert oversized.status_code == 400, oversized.text
    assert oversized.json()["errors"] == ["Phản hồi (reply) phải từ 1 đến 1000 ký tự."]
    db_session.expire_all()
    stored = db_session.get(Review, review_id)
    assert stored is not None
    assert stored.reply is None
    assert stored.replied_at is None

    reply = "ế" * 1000
    saved = await client.post(reply_url, headers=tutor.headers, json={"reply": f" {reply} "})
    assert saved.status_code == 200, saved.text
    assert saved.json()["data"]["reply"] == reply
    db_session.refresh(stored)
    assert stored.comment == comment
    assert stored.reply == reply
    assert stored.replied_at is not None


@pytest.mark.parametrize(
    ("resolved_violations", "expected_score"),
    [(4, Decimal("74.00")), (5, Decimal("70.00")), (6, Decimal("70.00"))],
)
def test_d30_diem_uy_tin_gioi_han_tru_diem_o_nam_vi_pham(  # FR-28, D30
    resolved_violations: int, expected_score: Decimal
) -> None:
    # AC-REVIEW-05/06 kiểm tra ở tầng service rằng chỉ vi phạm đã xử lý được tính.
    score = compute_reputation_score(
        average_stars=Decimal("4.00"),
        review_count=1,
        completed_sessions=1,
        cancelled_sessions=0,
        resolved_violations=resolved_violations,
    )
    assert score == expected_score


async def test_ac_review_05_cong_thuc_diem_uy_tin(  # AC-REVIEW-05, FR-28, D30
    client, db_session, tutor, admin, profile_factory, requests_factory, make_account, monkeypatch
) -> None:
    nightly_time = datetime(2026, 12, 7, 3, 0, tzinfo=VIETNAM_TIMEZONE).astimezone(timezone.utc)
    monkeypatch.setattr("app.services.reputation.utc_now", lambda: nightly_time)

    # Lộ trình chính có 8 Completed, 2 Cancelled, 1 Disputed.
    r_main, parent_main, app_main = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="Active",
        completed_sessions=8,
        cancelled_sessions=2,
        disputed_sessions=1,
    )

    # Tạo 3 lộ trình đã đánh giá 5, 4, 3 sao cho G cùng 1 báo cáo Resolved và 1 Dismissed.
    for idx, stars in enumerate((5, 4, 3), start=1):
        r_prev, p_prev, _ = _seed_roadmap(
            db_session,
            tutor=tutor,
            profile_factory=profile_factory,
            requests_factory=requests_factory,
            status="Ended",
        )
        db_session.add(
            Review(
                id=uuid4(),
                roadmap_id=r_prev.id,
                reviewer_id=p_prev.user_id,
                reviewee_id=tutor.user_id,
                stars=stars,
                comment=f"Đánh giá {idx}",
                created_at=NOW - timedelta(days=idx),
            )
        )

    db_session.add_all(
        [
            ViolationReport(
                id=uuid4(),
                reporter_id=parent_main.user_id,
                reported_user_id=tutor.user_id,
                application_id=app_main.id,
                category=ViolationCategory.NO_SHOW,
                description="Báo cáo đã xử lý vi phạm (tính vào V=1).",
                status="Resolved",
                resolution="Đã nhắc nhở.",
                handled_by=admin.user_id,
                created_at=NOW - timedelta(days=5),
                updated_at=NOW - timedelta(days=4),
                resolved_at=NOW - timedelta(days=4),
            ),
            ViolationReport(
                id=uuid4(),
                reporter_id=parent_main.user_id,
                reported_user_id=tutor.user_id,
                application_id=app_main.id,
                category=ViolationCategory.OTHER,
                description="Báo cáo đã bác bỏ (không tính vào V).",
                status="Dismissed",
                resolution="Không đủ căn cứ.",
                handled_by=admin.user_id,
                created_at=NOW - timedelta(days=6),
                updated_at=NOW - timedelta(days=5),
                resolved_at=NOW - timedelta(days=5),
            ),
        ]
    )
    tutor_g3 = make_account(2)
    db_session.commit()

    # G nhận thêm đánh giá 4 sao -> avg=4, S=0.8, C=8/10=0.8, V=1 -> score=80.00.
    rev = await client.post(
        f"{ROADMAPS}/{r_main.id}/reviews",
        headers=parent_main.headers,
        json={"stars": 4, "comment": "Ổn định"},
    )
    assert rev.status_code == 201, rev.text

    db_session.expire_all()
    tutor_row = db_session.get(Tutor, tutor.user_id)
    assert tutor_row is not None
    assert tutor_row.reputation_score == Decimal("80.00")

    my_rep = await client.get(REPUTATION_ME, headers=tutor.headers)
    assert my_rep.status_code == 200, my_rep.text
    rep_data = my_rep.json()["data"]
    assert rep_data["score"] == 80.0
    assert rep_data["averageStars"] == 4.0
    assert rep_data["reviewCount"] == 4
    assert rep_data["completedSessions"] == 8
    assert rep_data["cancelledSessions"] == 2
    assert rep_data["resolvedViolations"] == 1
    assert rep_data["calculatedAtUtc"] is not None

    # Chi tiết ứng viên (Parent xem) và chi tiết lộ trình đều có khối reputation.
    cand_detail = await client.get(
        f"/api/tutor-applications/{app_main.id}", headers=parent_main.headers
    )
    assert cand_detail.status_code == 200, cand_detail.text
    assert cand_detail.json()["data"]["reputation"] == {
        "score": 80.0,
        "averageStars": 4.0,
        "reviewCount": 4,
    }

    rm_detail = await client.get(f"{ROADMAPS}/{r_main.id}", headers=parent_main.headers)
    assert rm_detail.status_code == 200
    assert rm_detail.json()["data"]["relation"]["counterpart"]["reputation"]["score"] == 80.0

    # Admin gọi /api/reputation/me -> 403.
    assert (await client.get(REPUTATION_ME, headers=admin.headers)).status_code == 403

    # G3 mới đăng ký chưa có đánh giá -> tác vụ đêm giữ nguyên trạng thái chưa có điểm.
    assert run_reputation_recalculation_job(db_session, LoggingEmailSender()) >= 1
    db_session.expire_all()
    g3_row = db_session.get(Tutor, tutor_g3.user_id)
    assert g3_row is not None
    assert g3_row.reputation_score is None


async def test_ac_review_06_tinh_lai_khi_vi_pham_va_tac_vu_dem(  # AC-REVIEW-06, FR-28, FR-31, D15
    client, db_session, tutor, admin, profile_factory, requests_factory, monkeypatch
) -> None:
    nightly_time = datetime(2026, 12, 7, 3, 0, tzinfo=VIETNAM_TIMEZONE).astimezone(timezone.utc)
    monkeypatch.setattr("app.services.reputation.utc_now", lambda: nightly_time)

    roadmap, parent, application = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="Active",
        completed_sessions=8,
        cancelled_sessions=2,
    )
    # 3 đánh giá 4 sao để S=0.8, C=0.8, 1 Resolved trước -> score = 80.
    for stars in (5, 4, 3):
        r_prev, p_prev, _ = _seed_roadmap(
            db_session,
            tutor=tutor,
            profile_factory=profile_factory,
            requests_factory=requests_factory,
            status="Ended",
        )
        db_session.add(
            Review(
                id=uuid4(),
                roadmap_id=r_prev.id,
                reviewer_id=p_prev.user_id,
                reviewee_id=tutor.user_id,
                stars=stars,
                created_at=NOW - timedelta(days=1),
            )
        )
    db_session.add(
        ViolationReport(
            id=uuid4(),
            reporter_id=parent.user_id,
            reported_user_id=tutor.user_id,
            application_id=application.id,
            category=ViolationCategory.NO_SHOW,
            description="Vi phạm lần 1 đã kết luận.",
            status="Resolved",
            resolution="Cảnh cáo.",
            handled_by=admin.user_id,
            created_at=NOW - timedelta(days=10),
            updated_at=NOW - timedelta(days=9),
            resolved_at=NOW - timedelta(days=9),
        )
    )
    new_report = ViolationReport(
        id=uuid4(),
        reporter_id=parent.user_id,
        reported_user_id=tutor.user_id,
        application_id=application.id,
        category=ViolationCategory.NO_SHOW,
        description="Vi phạm lần 2 đang chờ xử lý.",
        status="Submitted",
        created_at=NOW - timedelta(days=1),
        updated_at=NOW - timedelta(days=1),
    )
    db_session.add(new_report)
    db_session.get(Tutor, tutor.user_id).reputation_score = Decimal("80.00")
    db_session.get(Parent, parent.user_id).reputation_score = None
    db_session.commit()

    resolve_res = await client.post(
        f"/api/violation-reports/{new_report.id}/resolve",
        headers=admin.headers,
        json={"resolution": "Xác nhận bỏ buổi.", "sanctionType": "Warning"},
    )
    assert resolve_res.status_code == 200, resolve_res.text

    db_session.expire_all()
    assert db_session.get(Tutor, tutor.user_id).reputation_score == Decimal("76.00")

    admin_rep_detail = await client.get(
        f"/api/violation-reports/{new_report.id}", headers=admin.headers
    )
    assert admin_rep_detail.status_code == 200
    assert admin_rep_detail.json()["data"]["reportedUser"]["reputation"]["score"] == 76.0

    # Trước 02:00 giờ VN -> chưa chạy.
    early_vn = datetime(2026, 12, 7, 1, 30, tzinfo=VIETNAM_TIMEZONE).astimezone(timezone.utc)
    monkeypatch.setattr("app.services.reputation.utc_now", lambda: early_vn)
    assert run_reputation_recalculation_job(db_session, LoggingEmailSender()) == 0
    assert db_session.get(Parent, parent.user_id).reputation_score is None

    # Parent nhận một đánh giá 5 sao -> có đủ điều kiện để tính điểm.
    db_session.add(
        Review(
            id=uuid4(),
            roadmap_id=roadmap.id,
            reviewer_id=tutor.user_id,
            reviewee_id=parent.user_id,
            stars=5,
            created_at=NOW,
        )
    )
    db_session.commit()

    # Sau 02:00 giờ VN -> chạy lần đầu tính điểm cho Parent, lần hai trong cùng ngày không đổi gì.
    monkeypatch.setattr("app.services.reputation.utc_now", lambda: nightly_time)
    noti_before = len(list(db_session.scalars(select(Notification.id))))
    assert run_reputation_recalculation_job(db_session, LoggingEmailSender()) >= 1
    db_session.expire_all()
    parent_score_after_first = db_session.get(Parent, parent.user_id).reputation_score
    assert parent_score_after_first is not None
    assert len(list(db_session.scalars(select(Notification.id)))) == noti_before

    assert run_reputation_recalculation_job(db_session, LoggingEmailSender()) == 0
    db_session.expire_all()
    assert db_session.get(Parent, parent.user_id).reputation_score == parent_score_after_first
    assert len(list(db_session.scalars(select(Notification.id)))) == noti_before


async def test_ac_review_07_gan_co_tu_dong(  # AC-REVIEW-07, FR-29, FR-30, D31
    client, db_session, tutor, admin, profile_factory, requests_factory, make_account
) -> None:
    # D31: 2/4 đánh giá là 1 sao vẫn chưa đủ số lượt đánh giá để gắn cờ.
    for idx, stars in enumerate((1, 1, 5), start=1):
        r, p, _ = _seed_roadmap(
            db_session,
            tutor=tutor,
            profile_factory=profile_factory,
            requests_factory=requests_factory,
            status="Active",
            completed_sessions=1,
        )
        db_session.add(
            Review(
                id=uuid4(),
                roadmap_id=r.id,
                reviewer_id=p.user_id,
                reviewee_id=tutor.user_id,
                stars=stars,
                created_at=NOW - timedelta(days=idx),
            )
        )
    r4, p4, _ = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        completed_sessions=1,
    )
    r5, p5, app5 = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="Active",
        completed_sessions=1,
    )
    r6, p6, _ = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="Active",
        completed_sessions=1,
    )

    # G2 có cờ LowRating đã xử lý, hiện có 10 đánh giá (4 cái 1 sao).
    g2 = make_account(2)
    for idx, stars in enumerate((1, 1, 1, 1, 5, 5, 5, 5, 5, 5), start=1):
        rg2, pg2, _ = _seed_roadmap(
            db_session,
            tutor=g2,
            profile_factory=profile_factory,
            requests_factory=requests_factory,
            status="Active",
            completed_sessions=1,
        )
        db_session.add(
            Review(
                id=uuid4(),
                roadmap_id=rg2.id,
                reviewer_id=pg2.user_id,
                reviewee_id=g2.user_id,
                stars=stars,
                created_at=NOW - timedelta(days=idx),
            )
        )
    db_session.add(
        ReputationFlag(
            id=uuid4(),
            tutor_id=g2.user_id,
            kind=ReputationFlagKind.LOW_RATING,
            reason="4/10 đánh giá 1 sao (40,0%)",
            created_at=NOW - timedelta(days=2),
            handled_at=NOW - timedelta(days=1),
            handled_by=admin.user_id,
            handling_note="Đã nhắc nhở.",
        )
    )
    rg2_11, pg2_11, _ = _seed_roadmap(
        db_session,
        tutor=g2,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="Active",
        completed_sessions=1,
    )
    rg2_12, pg2_12, _ = _seed_roadmap(
        db_session,
        tutor=g2,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="Active",
        completed_sessions=1,
    )
    db_session.commit()

    fourth_review = await client.post(
        f"{ROADMAPS}/{r4.id}/reviews", headers=p4.headers, json={"stars": 4}
    )
    assert fourth_review.status_code == 201, fourth_review.text
    assert (
        db_session.scalar(select(ReputationFlag).where(ReputationFlag.tutor_id == tutor.user_id))
        is None
    )

    # (a) G nhận đánh giá thứ 5 là 5 sao (2/5 = 40% > 30%) -> tạo cờ LowRating + báo Admin.
    assert (
        await client.post(f"{ROADMAPS}/{r5.id}/reviews", headers=p5.headers, json={"stars": 5})
    ).status_code == 201
    g_flags = list(
        db_session.scalars(select(ReputationFlag).where(ReputationFlag.tutor_id == tutor.user_id))
    )
    assert len(g_flags) == 1
    assert g_flags[0].kind == ReputationFlagKind.LOW_RATING
    assert "40,0%" in g_flags[0].reason
    admin_notis = list(
        db_session.scalars(
            select(Notification).where(
                Notification.recipient_id == admin.user_id,
                Notification.type == NotificationType.VIOLATION,
            )
        )
    )
    assert any(n.link == "/admin/violations?view=flags" for n in admin_notis)

    # (b) G nhận đánh giá thứ 6 là 1 sao -> không tạo thêm vì cờ chưa xử lý.
    assert (
        await client.post(f"{ROADMAPS}/{r6.id}/reviews", headers=p6.headers, json={"stars": 1})
    ).status_code == 201
    assert (
        len(
            list(
                db_session.scalars(
                    select(ReputationFlag).where(ReputationFlag.tutor_id == tutor.user_id)
                )
            )
        )
        == 1
    )

    # (c) G2 nhận 3 sao -> không tạo cờ mới.
    assert (
        await client.post(
            f"{ROADMAPS}/{rg2_11.id}/reviews", headers=pg2_11.headers, json={"stars": 3}
        )
    ).status_code == 201
    assert (
        len(
            list(
                db_session.scalars(
                    select(ReputationFlag).where(ReputationFlag.tutor_id == g2.user_id)
                )
            )
        )
        == 1
    )

    # (d) G2 nhận 1 sao -> tạo cờ LowRating mới.
    assert (
        await client.post(
            f"{ROADMAPS}/{rg2_12.id}/reviews", headers=pg2_12.headers, json={"stars": 1}
        )
    ).status_code == 201
    assert (
        len(
            list(
                db_session.scalars(
                    select(ReputationFlag).where(ReputationFlag.tutor_id == g2.user_id)
                )
            )
        )
        == 2
    )

    # (e) Báo cáo loại Fraud nhắm vào G -> tạo cờ FraudReport có report_id; (f) NoShow -> không tạo.
    fraud_res = await client.post(
        "/api/violation-reports",
        headers=p5.headers,
        data={
            "applicationId": str(app5.id),
            "category": ViolationCategory.FRAUD,
            "description": "Gia sư yêu cầu phụ huynh đóng thêm phí ngoài lộ trình đã chốt.",
        },
    )
    assert fraud_res.status_code == 201, fraud_res.text
    fraud_id = UUID(fraud_res.json()["data"]["id"])
    fraud_flag = db_session.scalar(
        select(ReputationFlag).where(ReputationFlag.report_id == fraud_id)
    )
    assert fraud_flag is not None
    assert fraud_flag.kind == ReputationFlagKind.FRAUD_REPORT

    noshow_res = await client.post(
        "/api/violation-reports",
        headers=p6.headers,
        data={
            "applicationId": str(r6.application_id),
            "category": ViolationCategory.NO_SHOW,
            "description": "Gia sư vắng buổi học không báo trước cho phụ huynh biết.",
        },
    )
    assert noshow_res.status_code == 201, noshow_res.text
    noshow_id = UUID(noshow_res.json()["data"]["id"])
    assert (
        db_session.scalar(select(ReputationFlag).where(ReputationFlag.report_id == noshow_id))
        is None
    )
    assert db_session.get(Tutor, tutor.user_id).user.is_active is True

    # Báo cáo loại Fraud do Gia sư gửi nhắm vào Phụ huynh -> KHÔNG tạo FraudReport flag (FR-29).
    parent_fraud_res = await client.post(
        "/api/violation-reports",
        headers=tutor.headers,
        data={
            "applicationId": str(app5.id),
            "category": ViolationCategory.FRAUD,
            "description": "Phụ huynh cung cấp thông tin học sinh không đúng sự thật.",
        },
    )
    assert parent_fraud_res.status_code == 201, parent_fraud_res.text
    parent_fraud_id = UUID(parent_fraud_res.json()["data"]["id"])
    assert (
        db_session.scalar(
            select(ReputationFlag).where(ReputationFlag.report_id == parent_fraud_id)
        )
        is None
    )

    # Biên đúng 30% (3/10) -> KHÔNG gắn cờ.
    g3 = make_account(2)
    for idx, stars in enumerate((1, 1, 1, 5, 5, 5, 5, 5, 5), start=1):
        rg3, pg3, _ = _seed_roadmap(
            db_session,
            tutor=g3,
            profile_factory=profile_factory,
            requests_factory=requests_factory,
            status="Active",
            completed_sessions=1,
        )
        db_session.add(
            Review(
                id=uuid4(),
                roadmap_id=rg3.id,
                reviewer_id=pg3.user_id,
                reviewee_id=g3.user_id,
                stars=stars,
                created_at=NOW - timedelta(days=idx),
            )
        )
    rg3_10, pg3_10, _ = _seed_roadmap(
        db_session,
        tutor=g3,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="Active",
        completed_sessions=1,
    )
    db_session.commit()
    assert (
        await client.post(
            f"{ROADMAPS}/{rg3_10.id}/reviews", headers=pg3_10.headers, json={"stars": 5}
        )
    ).status_code == 201
    assert (
        db_session.scalar(select(ReputationFlag).where(ReputationFlag.tutor_id == g3.user_id))
        is None
    )
    assert get_file_storage is not None


async def test_ac_review_08_admin_xu_ly_co(  # AC-REVIEW-08, FR-29, BR-22, BR-SCOPE-04
    client, db_session, tutor, admin, profile_factory, requests_factory, make_account
) -> None:
    r, p, _ = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        status="Active",
        completed_sessions=1,
    )
    db_session.add(
        Review(
            id=uuid4(),
            roadmap_id=r.id,
            reviewer_id=p.user_id,
            reviewee_id=tutor.user_id,
            stars=1,
            comment="Đánh giá 1 sao.",
            created_at=NOW - timedelta(hours=2),
        )
    )
    flag = ReputationFlag(
        id=uuid4(),
        tutor_id=tutor.user_id,
        kind=ReputationFlagKind.LOW_RATING,
        reason="5/10 đánh giá 1 sao (50,0%)",
        created_at=NOW - timedelta(hours=1),
    )
    db_session.add(flag)
    db_session.commit()

    assert (await client.get(FLAGS, headers=tutor.headers)).status_code == 403
    assert (await client.get(FLAGS, headers=p.headers)).status_code == 403

    open_list = await client.get(FLAGS, headers=admin.headers)
    assert open_list.status_code == 200
    assert open_list.json()["data"]["totalCount"] == 1
    assert open_list.json()["data"]["items"][0]["id"] == str(flag.id)

    tutor_reviews = await client.get(f"{FLAGS}/{flag.id}/reviews", headers=admin.headers)
    assert tutor_reviews.status_code == 200
    assert tutor_reviews.json()["data"]["totalCount"] == 1
    assert tutor_reviews.json()["data"]["items"][0]["stars"] == 1

    overflow_page = await client.get(
        f"{FLAGS}/{flag.id}/reviews?page=2147483648", headers=admin.headers
    )
    assert overflow_page.status_code == 400

    bad_handle = await client.post(
        f"{FLAGS}/{flag.id}/handle",
        headers=admin.headers,
        json={"note": "   "},
    )
    assert bad_handle.status_code == 400

    ok_handle = await client.post(
        f"{FLAGS}/{flag.id}/handle",
        headers=admin.headers,
        json={"note": "  Đã kiểm tra lịch sử dạy học và nhắc nhở gia sư.  "},
    )
    assert ok_handle.status_code == 200, ok_handle.text
    handled_data = ok_handle.json()["data"]
    admin_row = db_session.get(User, admin.user_id)
    assert admin_row is not None
    assert handled_data["handledByName"] == admin_row.full_name
    assert handled_data["handlingNote"] == "Đã kiểm tra lịch sử dạy học và nhắc nhở gia sư."

    dup_handle = await client.post(
        f"{FLAGS}/{flag.id}/handle",
        headers=admin.headers,
        json={"note": "Xử lý lại"},
    )
    assert (dup_handle.status_code, dup_handle.json()["message"]) == (
        409,
        "Cờ cảnh báo này đã được xử lý.",
    )

    open_after = await client.get(f"{FLAGS}?status=Open", headers=admin.headers)
    handled_after = await client.get(f"{FLAGS}?status=Handled", headers=admin.headers)
    assert open_after.json()["data"]["totalCount"] == 0
    assert handled_after.json()["data"]["totalCount"] == 1

    logs = list(
        db_session.scalars(
            select(AuditLog).where(
                AuditLog.entity == "ReputationFlag", AuditLog.entity_id == flag.id
            )
        )
    )
    assert len(logs) == 1
    assert (logs[0].from_status, logs[0].to_status) == ("Open", "Handled")

    if db_session.bind.dialect.name == "postgresql":
        other_admin = make_account(1)
        f2 = ReputationFlag(
            id=uuid4(),
            tutor_id=tutor.user_id,
            kind=ReputationFlagKind.LOW_RATING,
            reason="6/11 đánh giá 1 sao (54,5%)",
            created_at=NOW,
        )
        db_session.add(f2)
        db_session.commit()
        barrier = Barrier(2, timeout=5)

        def handle_concurrent(actor_id: UUID) -> int:
            with Session(db_session.bind, autoflush=False, expire_on_commit=False) as session:
                svc = ReputationFlagService(
                    ReputationFlagRepository(session),
                    AuditLogService(AuditLogRepository(session)),
                    NotificationService(NotificationRepository(session), LoggingEmailSender()),
                )
                barrier.wait()
                try:
                    svc.handle_flag(actor_id, f2.id, note="Đã xem xét")
                    return 200
                except ConflictError:
                    return 409

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = sorted(
                f.result(timeout=10)
                for f in (
                    pool.submit(handle_concurrent, admin.user_id),
                    pool.submit(handle_concurrent, other_admin.user_id),
                )
            )
        assert statuses == [200, 409]


async def test_chua_co_danh_gia_thi_khong_co_diem_uy_tin(  # FR-28
    client, db_session, tutor, profile_factory, requests_factory, monkeypatch
) -> None:
    assert (
        compute_reputation_score(
            average_stars=None,
            review_count=0,
            completed_sessions=3,
            cancelled_sessions=0,
            resolved_violations=0,
        )
        is None
    )

    # Điểm 90 mặc định lưu từ trước: API ẩn ngay, tác vụ đêm đưa về rỗng.
    _, parent, application = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        completed_sessions=1,
    )
    db_session.get(Tutor, tutor.user_id).reputation_score = Decimal("90.00")
    db_session.commit()
    mine = await client.get(REPUTATION_ME, headers=tutor.headers)
    assert (mine.json()["data"]["score"], mine.json()["data"]["reviewCount"]) == (None, 0)
    candidate = await client.get(
        f"/api/tutor-applications/{application.id}", headers=parent.headers
    )
    assert candidate.json()["data"]["reputation"]["score"] is None

    nightly_time = datetime(2026, 12, 7, 3, 0, tzinfo=VIETNAM_TIMEZONE).astimezone(timezone.utc)
    monkeypatch.setattr("app.services.reputation.utc_now", lambda: nightly_time)
    run_reputation_recalculation_job(db_session, LoggingEmailSender())
    db_session.expire_all()
    assert db_session.get(Tutor, tutor.user_id).reputation_score is None


async def test_ket_thuc_lo_trinh_khong_lam_giam_ty_le_hoan_thanh(  # FR-15, FR-28
    client, db_session, tutor, profile_factory, requests_factory
) -> None:
    roadmap, parent, _ = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
        completed_sessions=3,
        cancelled_sessions=1,
    )
    for days in (1, 2):
        start_at = NOW + timedelta(days=days)
        db_session.add(
            ClassSession(
                id=uuid4(),
                roadmap_id=roadmap.id,
                scheduled_start_at=start_at,
                scheduled_end_at=start_at + timedelta(hours=1),
                status="Scheduled",
                created_at=NOW,
                updated_at=NOW,
            )
        )
    db_session.commit()

    ended = await client.post(f"{ROADMAPS}/{roadmap.id}/end", headers=tutor.headers)
    assert ended.status_code == 200, ended.text
    cancelled = list(
        db_session.scalars(
            select(ClassSession.id).where(
                ClassSession.roadmap_id == roadmap.id, ClassSession.status == "Cancelled"
            )
        )
    )
    assert len(cancelled) == 3

    # Chỉ buổi hủy thông thường được tính, ở cả API cá nhân lẫn truy vấn gộp của tác vụ đêm.
    for account in (tutor, parent):
        data = (await client.get(REPUTATION_ME, headers=account.headers)).json()["data"]
        assert (data["completedSessions"], data["cancelledSessions"]) == (3, 1)
    user_ids = {tutor.user_id, parent.user_id}
    assert ReputationRepository(db_session).get_bulk_session_counts(user_ids) == {
        user_id: (3, 1) for user_id in user_ids
    }


async def test_worker_reputation_run_due_jobs_qua_moc_2_gio_vn(  # FR-28, D15
    db_session: Session,
    tutor,
    profile_factory,
    requests_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    roadmap, parent, _ = _seed_roadmap(
        db_session,
        tutor=tutor,
        profile_factory=profile_factory,
        requests_factory=requests_factory,
    )
    db_session.add(
        Review(
            id=uuid4(),
            roadmap_id=roadmap.id,
            reviewer_id=parent.user_id,
            reviewee_id=tutor.user_id,
            stars=4,
            created_at=NOW,
        )
    )
    db_session.commit()
    reputation_job = next(
        job for job in build_default_jobs() if job.name == REPUTATION_JOB_NAME
    )
    assert reputation_job.interval_seconds == HOURLY_INTERVAL_SECONDS

    def make_session() -> Session:
        return Session(bind=db_session.bind, autoflush=False, expire_on_commit=False)

    last_runs: dict[str, float] = {}
    early_vn = datetime(2026, 12, 7, 1, 30, tzinfo=VIETNAM_TIMEZONE).astimezone(timezone.utc)
    after_2am_vn = datetime(2026, 12, 7, 2, 30, tzinfo=VIETNAM_TIMEZONE).astimezone(timezone.utc)
    later_vn = datetime(2026, 12, 7, 3, 30, tzinfo=VIETNAM_TIMEZONE).astimezone(timezone.utc)

    # 01:30 VN -> thoát sớm trả 0, nhưng không khóa 24h.
    monkeypatch.setattr("app.services.reputation.utc_now", lambda: early_vn)
    first = run_due_jobs(
        [reputation_job],
        last_runs=last_runs,
        now_monotonic=1000.0,
        session_factory=make_session,
        email_sender=LoggingEmailSender(),
    )
    assert len(first) == 1
    assert (first[0].succeeded, first[0].processed) == (True, 0)
    assert db_session.get(Tutor, tutor.user_id).reputation_score is None

    # 1 giờ sau (02:30 VN) -> job chạy và tính điểm cho tutor.
    monkeypatch.setattr("app.services.reputation.utc_now", lambda: after_2am_vn)
    second = run_due_jobs(
        [reputation_job],
        last_runs=last_runs,
        now_monotonic=1000.0 + HOURLY_INTERVAL_SECONDS,
        session_factory=make_session,
        email_sender=LoggingEmailSender(),
    )
    assert len(second) == 1
    # Gia sư có điểm mới, phụ huynh cùng lộ trình được ghi nhận lần tính đầu dù chưa có điểm.
    assert (second[0].succeeded, second[0].processed) == (True, 2)
    db_session.expire_all()
    assert db_session.get(Tutor, tutor.user_id).reputation_score == Decimal("90.00")

    # 03:30 VN cùng ngày -> đã chạy trong ngày nên không cập nhật lại.
    monkeypatch.setattr("app.services.reputation.utc_now", lambda: later_vn)
    third = run_due_jobs(
        [reputation_job],
        last_runs=last_runs,
        now_monotonic=1000.0 + 2 * HOURLY_INTERVAL_SECONDS,
        session_factory=make_session,
        email_sender=LoggingEmailSender(),
    )
    assert len(third) == 1
    assert (third[0].succeeded, third[0].processed) == (True, 0)


async def test_postgresql_dong_thoi_gan_co_va_worker_job_states(  # FR-28, FR-29, NFR-03
    db_session: Session, tutor, profile_factory, make_account, monkeypatch: pytest.MonkeyPatch
) -> None:
    if db_session.bind.dialect.name != "postgresql":
        pytest.skip("Cần PostgreSQL để kiểm tra khóa hàng đồng thời cho cờ và worker_job_states.")

    # 1. Hai phụ huynh ở 2 lộ trình khác nhau cùng đánh giá 1 sao cho cùng gia sư tại ngưỡng.
    for idx, stars in enumerate((1, 1, 5, 5), start=1):
        p_prev = make_account(3)
        r_prev = _seed_roadmap_for_parent(
            db_session,
            tutor=tutor,
            parent=p_prev,
            profile_factory=profile_factory,
        )
        db_session.add(
            Review(
                id=uuid4(),
                roadmap_id=r_prev.id,
                reviewer_id=p_prev.user_id,
                reviewee_id=tutor.user_id,
                stars=stars,
                created_at=NOW - timedelta(days=idx),
            )
        )
    p_a = make_account(3)
    p_b = make_account(3)
    r_a = _seed_roadmap_for_parent(
        db_session, tutor=tutor, parent=p_a, profile_factory=profile_factory
    )
    r_b = _seed_roadmap_for_parent(
        db_session, tutor=tutor, parent=p_b, profile_factory=profile_factory
    )
    db_session.commit()

    review_barrier = Barrier(2, timeout=5)

    def submit_one_star(parent_id: UUID, roadmap_id: UUID, label: str) -> int:
        with Session(db_session.bind, autoflush=False, expire_on_commit=False) as session:
            notifications = NotificationService(
                NotificationRepository(session), LoggingEmailSender()
            )
            audit = AuditLogService(AuditLogRepository(session))
            rep_svc = ReputationService(ReputationRepository(session))
            flag_svc = ReputationFlagService(
                ReputationFlagRepository(session), audit, notifications
            )
            svc = ReviewService(
                ReviewRepository(session), rep_svc, flag_svc, audit, notifications
            )
            review_barrier.wait()
            svc.create_review(
                parent_id,
                roadmap_id,
                CreateReviewRequest(stars=1, comment="Không đạt yêu cầu."),
                reviewer_name=label,
            )
            return 201

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = sorted(
            f.result(timeout=10)
            for f in (
                pool.submit(submit_one_star, p_a.user_id, r_a.id, "Phụ huynh A"),
                pool.submit(submit_one_star, p_b.user_id, r_b.id, "Phụ huynh B"),
            )
        )
    assert results == [201, 201]
    db_session.expire_all()
    flags = list(
        db_session.scalars(
            select(ReputationFlag).where(
                ReputationFlag.tutor_id == tutor.user_id,
                ReputationFlag.kind == ReputationFlagKind.LOW_RATING,
            )
        )
    )
    assert len(flags) == 1

    # 2. Hai worker đồng thời chạy run_reputation_recalculation_job khi worker_job_states trống.
    nightly_time = datetime(2026, 12, 7, 3, 0, tzinfo=VIETNAM_TIMEZONE).astimezone(timezone.utc)
    monkeypatch.setattr("app.services.reputation.utc_now", lambda: nightly_time)
    worker_barrier = Barrier(2, timeout=5)

    def run_worker_concurrent() -> int:
        with Session(db_session.bind, autoflush=False, expire_on_commit=False) as session:
            worker_barrier.wait()
            return run_reputation_recalculation_job(session, LoggingEmailSender())

    with ThreadPoolExecutor(max_workers=2) as pool:
        worker_counts = sorted(
            f.result(timeout=10)
            for f in (pool.submit(run_worker_concurrent), pool.submit(run_worker_concurrent))
        )
    assert worker_counts[0] == 0
    assert worker_counts[1] >= 1
    assert len(list(db_session.scalars(select(WorkerJobState)))) == 1
