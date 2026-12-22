import re
import time
from collections.abc import Awaitable, Callable
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.routing import APIRoute
from httpx import AsyncClient
from sqlalchemy import event, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.constants import ROLE_ID_TUTOR, NotificationType
from app.core.email_sender import LoggingEmailSender
from app.core.wards import normalize_ward
from app.db.models import (
    ClassSession,
    Conversation,
    LearningRoadmap,
    Notification,
    ProgressReport,
    RoadmapPlanItem,
    SavedTutorRequest,
    Subject,
    TuitionInvoice,
    Tutor,
    TutorApplication,
    TutorProfile,
    TutorProfileSubject,
    TutorRequest,
    User,
    ViolationReport,
)
from app.demo.seeder import (
    DEFAULT_ADMIN_EMAIL,
    DEFAULT_PARENT_EMAIL,
    DEFAULT_TUTOR_EMAIL,
    DEMO_PARENT2_EMAIL,
    DEMO_TUTOR2_EMAIL,
    _ensure_local_auth_user,
    demo_uuid,
    seed_demo_data,
)
from app.main import app
from app.repositories.notifications import NotificationRepository
from app.repositories.progress_reports import ProgressReportRepository
from app.repositories.tuition_invoices import TuitionInvoiceRepository
from app.services.notifications import NotificationService
from app.services.progress_reports import ProgressReportService
from app.services.tuition_billing import TuitionBillingService

pytestmark = pytest.mark.anyio

_DUMMY_UUID = "00000000-0000-4000-8000-000000000001"
_SELECT_RE = re.compile(r"^(?:SELECT|WITH)\b", re.IGNORECASE)


def _auth(make_token: Callable[[UUID], str], user: User) -> dict[str, str]:
    assert user.auth_user_id is not None
    return {"Authorization": f"Bearer {make_token(user.auth_user_id)}"}


def _get_user(db_session: Session, email: str) -> User:
    user = db_session.scalar(select(User).where(User.login_identifier == email))
    assert user is not None
    return user


def _link_demo_accounts(db_session: Session) -> dict[str, User]:
    accounts = {
        "tutor1": _get_user(db_session, DEFAULT_TUTOR_EMAIL),
        "tutor2": _get_user(db_session, DEMO_TUTOR2_EMAIL),
        "parent1": _get_user(db_session, DEFAULT_PARENT_EMAIL),
        "parent2": _get_user(db_session, DEMO_PARENT2_EMAIL),
        "admin": _get_user(db_session, DEFAULT_ADMIN_EMAIL),
    }
    for user in accounts.values():
        if user.auth_user_id is None:
            auth_id = uuid4()
            _ensure_local_auth_user(db_session, auth_id)
            user.auth_user_id = auth_id
    db_session.flush()
    return accounts


def _seed_scale_dataset(
    db_session: Session, *, extra_count: int = 25
) -> tuple[dict[str, User], UUID]:
    """Khởi tạo bộ demo 3 vai trò và bổ sung dữ liệu quy mô vừa (>25 bản ghi mỗi danh sách)."""
    seed_demo_data(db_session)
    users = _link_demo_accounts(db_session)
    tutor1 = users["tutor1"]
    parent1 = users["parent1"]

    subject = db_session.scalar(select(Subject).order_by(Subject.id.asc()))
    assert subject is not None
    student_id = demo_uuid("student:p1:1")
    tutor1_profile_id = demo_uuid("profile:tutor1:approved")
    recruiting_req_id = demo_uuid("request:p1:recruiting_phys")
    active_roadmap_id = demo_uuid("roadmap:active_math")

    base_now = datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc)
    future_expiry = datetime(2027, 2, 28, 23, 59, tzinfo=timezone.utc)
    ward_name = "Phường Thảo Điền"
    ward_key = normalize_ward(ward_name)

    for idx in range(extra_count):
        ts = base_now + timedelta(minutes=idx)

        # 1) Yêu cầu tuyển dụng Approved cho luồng search, saved và tutor_requests/mine.
        approved_req_id = uuid4()
        db_session.add(
            TutorRequest(
                id=approved_req_id,
                parent_id=parent1.id,
                student_id=student_id,
                subject_id=subject.id,
                title=f"Tìm gia sư ôn luyện chuyên đề #{idx + 1}",
                education_level="UpperSecondary",
                teaching_mode="Both",
                province="TP. Hồ Chí Minh",
                ward=ward_name,
                ward_key=ward_key,
                address="12 Xuân Thủy",
                sessions_per_week=2,
                min_fee=200_000,
                max_fee=280_000,
                requirements="Kiên nhẫn, bám sát đề cương ôn tập trên lớp.",
                status="Recruiting",
                expires_at=future_expiry,
                submitted_at=ts,
                reviewed_by=users["admin"].id,
                reviewed_at=ts,
                created_at=ts,
                updated_at=ts,
            )
        )
        db_session.add(
            SavedTutorRequest(tutor_id=tutor1.id, request_id=approved_req_id, saved_at=ts)
        )

        # 2) Gia sư phụ + hồ sơ Approved + ứng tuyển vào request recruiting_phys.
        extra_tutor_id = uuid4()
        extra_tutor_auth = uuid4()
        _ensure_local_auth_user(db_session, extra_tutor_auth)
        db_session.add(
            User(
                id=extra_tutor_id,
                auth_user_id=extra_tutor_auth,
                role_id=ROLE_ID_TUTOR,
                full_name=f"Gia sư quy mô #{idx + 1}",
                login_identifier=f"scale.tutor.{idx + 1}@example.com",
                is_active=True,
                token_version=0,
                created_at=ts,
            )
        )
        db_session.add(Tutor(user_id=extra_tutor_id, phone=f"091{idx:07d}"))
        db_session.flush()
        extra_profile_id = uuid4()
        db_session.add(
            TutorProfile(
                id=extra_profile_id,
                tutor_id=extra_tutor_id,
                title=f"Gia sư Toán - Lý kinh nghiệm #{idx + 1}",
                description="Giảng dạy bám sát chương trình và rèn kỹ năng tự giải.",
                education_level="UpperSecondary",
                teaching_mode="Both",
                province="TP. Hồ Chí Minh",
                teaching_wards=["Phường Bến Nghé", ward_name],
                expected_fee_per_session=220_000,
                status="Approved",
                availability="Accepting",
                is_default=True,
                submitted_at=ts,
                reviewed_by=users["admin"].id,
                reviewed_at=ts,
                created_at=ts,
                updated_at=ts,
            )
        )
        db_session.flush()
        db_session.add(TutorProfileSubject(profile_id=extra_profile_id, subject_id=subject.id))
        db_session.add(
            TutorApplication(
                id=uuid4(),
                request_id=recruiting_req_id,
                tutor_id=extra_tutor_id,
                profile_id=extra_profile_id,
                introduction=f"Em đã dạy chuyên đề này {idx + 2} khóa học sinh lớp 11.",
                status="Pending",
                created_at=ts,
                updated_at=ts,
            )
        )

        # 3) Yêu cầu Hired + ứng tuyển của tutor1 + hội thoại + lộ trình Active.
        hired_req_id = uuid4()
        db_session.add(
            TutorRequest(
                id=hired_req_id,
                parent_id=parent1.id,
                student_id=student_id,
                subject_id=subject.id,
                title=f"Lớp kèm mục tiêu tuần #{idx + 1}",
                education_level="UpperSecondary",
                teaching_mode="Online",
                province=None,
                ward=None,
                ward_key=None,
                address=None,
                sessions_per_week=2,
                min_fee=200_000,
                max_fee=260_000,
                requirements="Tổng hợp kiến thức trọng tâm mỗi tuần.",
                status="Hired",
                expires_at=future_expiry,
                submitted_at=ts,
                reviewed_by=users["admin"].id,
                reviewed_at=ts,
                created_at=ts,
                updated_at=ts,
            )
        )
        db_session.flush()
        t1_app_id = uuid4()
        db_session.add(
            TutorApplication(
                id=t1_app_id,
                request_id=hired_req_id,
                tutor_id=tutor1.id,
                profile_id=tutor1_profile_id,
                introduction=f"Em nhận kèm lớp tuần #{idx + 1} theo đúng khung giờ rảnh.",
                status="Hired",
                created_at=ts,
                updated_at=ts,
            )
        )
        db_session.flush()
        db_session.add(Conversation(id=uuid4(), application_id=t1_app_id, created_at=ts))
        db_session.add(
            LearningRoadmap(
                id=uuid4(),
                application_id=t1_app_id,
                tutor_id=tutor1.id,
                parent_id=parent1.id,
                student_id=student_id,
                subject_id=subject.id,
                goal=f"Củng cố chuyên đề #{idx + 1} đạt điểm khá giỏi.",
                schedule_slots=[{"dayOfWeek": 2, "startTime": "19:00", "endTime": "20:30"}],
                schedule_note=None,
                fee_per_session=220_000,
                start_date=date(2026, 11, 2),
                end_date=date(2027, 3, 28),
                sessions_generated_through=None,
                status="Active",
                parent_feedback=None,
                submitted_at=ts,
                approved_at=ts,
                created_at=ts,
                updated_at=ts,
            )
        )

        # 4) Buổi học, báo cáo tiến độ, hóa đơn học phí và thông báo cho tutor1.
        sess_start = datetime(2027, 1, 5, 12, 0, tzinfo=timezone.utc) + timedelta(days=idx)
        db_session.add(
            ClassSession(
                id=uuid4(),
                roadmap_id=active_roadmap_id,
                scheduled_start_at=sess_start,
                scheduled_end_at=sess_start + timedelta(minutes=90),
                status="Scheduled",
                created_at=ts,
                updated_at=ts,
            )
        )
        report_start = date(2025, 1, 6) + timedelta(days=7 * idx)
        db_session.add(
            ProgressReport(
                id=uuid4(),
                roadmap_id=active_roadmap_id,
                period_start=report_start,
                period_end=report_start + timedelta(days=6),
                sessions_completed=2,
                plan_completion_percent=50,
                average_score=Decimal("8.5"),
                is_behind_schedule=False,
                tutor_comment="Học sinh tiếp thu tốt bài luyện tuần.",
                is_auto=True,
                generated_at=ts,
            )
        )
        inv_year = 2021 + (idx // 12)
        inv_month = (idx % 12) + 1
        period_day = date(inv_year, inv_month, 1)
        db_session.add(
            TuitionInvoice(
                id=uuid4(),
                roadmap_id=active_roadmap_id,
                period_month=period_day,
                session_count=4,
                amount=800_000,
                due_date=date(inv_year, inv_month, 15),
                status="Paid",
                created_at=ts,
                updated_at=ts,
            )
        )
        db_session.add(
            Notification(
                id=uuid4(),
                recipient_id=tutor1.id,
                type=NotificationType.ROADMAP,
                title=f"Cập nhật lộ trình #{idx + 1}",
                message="Phụ huynh đã xem kế hoạch học tuần mới.",
                link=f"/learning-roadmaps/{active_roadmap_id}",
                is_read=False,
                created_at=ts,
            )
        )

    db_session.commit()
    return users, recruiting_req_id


@contextmanager
def _capture_select_count(engine: Engine):
    statements: list[str] = []

    def before_cursor_execute(
        conn, cursor, statement, parameters, context, executemany  # type: ignore[no-untyped-def]
    ) -> None:
        del conn, cursor, parameters, context, executemany
        if _SELECT_RE.match(statement.lstrip()):
            statements.append(statement)

    event.listen(engine, "before_cursor_execute", before_cursor_execute)
    try:
        yield statements
    finally:
        event.remove(engine, "before_cursor_execute", before_cursor_execute)


async def _measure_selects(
    engine: Engine, call: Callable[[], Awaitable[Any]]
) -> tuple[Any, int, float]:
    with _capture_select_count(engine) as selects:
        t0 = time.perf_counter()
        result = await call()
        elapsed = time.perf_counter() - t0
    return result, len(selects), elapsed


async def test_nfr_01_server_pagination_empty_filters_and_short_circuit(
    client: AsyncClient,
    db_session: Session,
    make_token: Callable[[UUID], str],
) -> None:
    """NFR-01: Phân trang <= 100, lọc rỗng 200 và short-circuit khi trang vượt ngưỡng."""
    users, recruiting_req_id = _seed_scale_dataset(db_session, extra_count=22)
    tutor_headers = _auth(make_token, users["tutor1"])
    parent_headers = _auth(make_token, users["parent1"])
    admin_headers = _auth(make_token, users["admin"])
    active_rm_id = demo_uuid("roadmap:active_math")
    flag_id = demo_uuid("flag:t2:low_rating")

    paginated_cases = [
        ("tutor", tutor_headers, "/api/tutor-requests/search"),
        ("tutor", tutor_headers, "/api/saved-tutor-requests"),
        ("tutor", tutor_headers, "/api/tutor-applications/mine"),
        ("tutor", tutor_headers, "/api/notifications"),
        ("tutor", tutor_headers, "/api/conversations/mine"),
        ("tutor", tutor_headers, "/api/learning-roadmaps/mine"),
        ("tutor", tutor_headers, f"/api/learning-roadmaps/{active_rm_id}/sessions"),
        ("tutor", tutor_headers, f"/api/learning-roadmaps/{active_rm_id}/progress-reports"),
        ("tutor", tutor_headers, "/api/tuition-invoices/mine"),
        ("tutor", tutor_headers, "/api/violation-reports/mine"),
        ("parent", parent_headers, "/api/tutor-requests/mine"),
        ("parent", parent_headers, f"/api/tutor-requests/{recruiting_req_id}/applications"),
        ("admin", admin_headers, "/api/tutor-profiles"),
        ("admin", admin_headers, "/api/tutor-requests"),
        ("admin", admin_headers, "/api/student-verifications"),
        ("admin", admin_headers, "/api/violation-reports"),
        ("admin", admin_headers, "/api/reputation-flags"),
        ("admin", admin_headers, f"/api/reputation-flags/{flag_id}/reviews"),
    ]

    for _, headers, path in paginated_cases:
        default_resp = await client.get(path, headers=headers)
        assert default_resp.status_code == 200, path
        data = default_resp.json()["data"]
        assert data["page"] == 1
        assert data["pageSize"] == 20
        assert len(data["items"]) <= 20

        max_resp = await client.get(f"{path}?page=1&pageSize=100", headers=headers)
        assert max_resp.status_code == 200, path

        for bad_qs in ("page=1&pageSize=101", "page=0&pageSize=20", "page=2147483648"):
            bad_resp = await client.get(f"{path}?{bad_qs}", headers=headers)
            assert bad_resp.status_code == 400, f"{path}?{bad_qs} -> {bad_resp.status_code}"

    # S11-03: Bộ lọc rỗng (?status=&studentId=) không trả 400.
    empty_sess = await client.get(
        f"/api/learning-roadmaps/{active_rm_id}/sessions?status=",
        headers=tutor_headers,
    )
    assert empty_sess.status_code == 200
    empty_reqs = await client.get(
        "/api/tutor-requests/mine?status=&studentId=",
        headers=parent_headers,
    )
    assert empty_reqs.status_code == 200

    # Short-circuit khi page vượt tổng bản ghi: trả rỗng với <= 4 SELECT.
    engine = db_session.get_bind().engine
    req_apps_url = f"/api/tutor-requests/{recruiting_req_id}/applications?page=999&pageSize=20"
    out_of_range_endpoints = [
        (tutor_headers, "/api/tutor-requests/search?page=999&pageSize=20"),
        (tutor_headers, "/api/tutor-applications/mine?page=999&pageSize=20"),
        (tutor_headers, "/api/notifications?page=999&pageSize=20"),
        (tutor_headers, f"/api/learning-roadmaps/{active_rm_id}/sessions?page=999&pageSize=20"),
        (tutor_headers, "/api/tuition-invoices/mine?page=999&pageSize=20"),
        (parent_headers, req_apps_url),
        (admin_headers, "/api/tutor-profiles?page=999&pageSize=20"),
        (admin_headers, "/api/tutor-requests?page=999&pageSize=20"),
    ]
    for headers, url in out_of_range_endpoints:
        resp, select_count, _ = await _measure_selects(
            engine, lambda u=url, h=headers: client.get(u, headers=h)
        )
        assert resp.status_code == 200, url
        assert resp.json()["data"]["items"] == []
        assert resp.json()["data"]["totalCount"] > 0
        assert select_count <= 4, f"{url} thực thi quá nhiều SELECT khi trang trống: {select_count}"


async def test_nfr_01_bounded_queries_no_n_plus_1_and_latency_under_3s(
    client: AsyncClient,
    db_session: Session,
    make_token: Callable[[UUID], str],
) -> None:
    """NFR-01: Số câu SQL O(1) khi tăng trang (5 -> 50) và thời gian phản hồi <= 3 giây."""
    users, recruiting_req_id = _seed_scale_dataset(db_session, extra_count=25)
    tutor_headers = _auth(make_token, users["tutor1"])
    parent_headers = _auth(make_token, users["parent1"])
    admin_headers = _auth(make_token, users["admin"])
    active_rm_id = demo_uuid("roadmap:active_math")
    engine = db_session.get_bind().engine

    # Với > 25 bản ghi, pageSize=5 và pageSize=50 phải giữ nguyên số SELECT (không N+1).
    n_plus_1_targets = [
        (tutor_headers, "/api/tutor-requests/search"),
        (tutor_headers, "/api/saved-tutor-requests"),
        (tutor_headers, "/api/tutor-applications/mine"),
        (tutor_headers, "/api/conversations/mine"),
        (tutor_headers, "/api/learning-roadmaps/mine"),
        (tutor_headers, f"/api/learning-roadmaps/{active_rm_id}/sessions"),
        (tutor_headers, f"/api/learning-roadmaps/{active_rm_id}/progress-reports"),
        (tutor_headers, "/api/tuition-invoices/mine"),
        (tutor_headers, "/api/notifications"),
        (parent_headers, "/api/tutor-requests/mine"),
        (parent_headers, f"/api/tutor-requests/{recruiting_req_id}/applications"),
        (admin_headers, "/api/tutor-profiles?status=Approved"),
        (admin_headers, "/api/tutor-requests?status=Recruiting"),
    ]

    latencies: list[float] = []
    for headers, path in n_plus_1_targets:
        sep = "&" if "?" in path else "?"
        u5 = f"{path}{sep}page=1&pageSize=5"
        u50 = f"{path}{sep}page=1&pageSize=50"
        resp_5, q5, t5 = await _measure_selects(
            engine, lambda u=u5, h=headers: client.get(u, headers=h)
        )
        resp_50, q50, t50 = await _measure_selects(
            engine, lambda u=u50, h=headers: client.get(u, headers=h)
        )
        assert resp_5.status_code == 200, path
        assert resp_50.status_code == 200, path
        assert len(resp_5.json()["data"]["items"]) == 5, path
        assert len(resp_50.json()["data"]["items"]) >= 25, path
        assert q50 <= q5, f"Phát hiện N+1 tại {path}: pageSize=5 dùng {q5} SELECT, 50 dùng {q50}"
        assert q50 <= 12, f"Số truy vấn tại {path} quá cao: {q50}"
        latencies.extend([t5, t50])

    # Kiểm tra thêm tutor-profiles/mine và admin/dashboard đều hằng số truy vấn và < 3 giây.
    for headers, url, max_q in (
        (tutor_headers, "/api/tutor-profiles/mine", 5),
        (admin_headers, "/api/admin/dashboard", 15),
    ):
        resp, q_count, elapsed = await _measure_selects(
            engine, lambda u=url, h=headers: client.get(u, headers=h)
        )
        assert resp.status_code == 200, url
        assert q_count <= max_q, f"{url} dùng {q_count} SELECT (vượt ngưỡng {max_q})"
        latencies.append(elapsed)

    assert max(latencies) < 3.0, f"Thời gian phản hồi vượt 3 giây: {max(latencies):.3f}s"


async def test_nfr_01_weekly_progress_worker_batch_queries_and_ended_roadmap_skip(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S11-03: Worker dùng bulk query (không 3N) và list_reports bỏ qua plan khi Ended."""
    seed_demo_data(db_session)
    engine = db_session.get_bind().engine
    notifications = NotificationService(NotificationRepository(db_session), LoggingEmailSender())
    service = ProgressReportService(ProgressReportRepository(db_session), notifications)

    monkeypatch.setattr(
        "app.services.progress_reports.utc_now",
        lambda: datetime(2026, 11, 23, 9, 0, tzinfo=timezone.utc),
    )

    with _capture_select_count(engine) as worker_selects:
        generated = service.generate_weekly_reports(batch_size=100)
        db_session.flush()
    assert generated >= 1
    assert len(worker_selects) <= 8

    # Lần chạy lại cùng tuần phải idempotent (0 báo cáo trùng).
    assert service.generate_weekly_reports(batch_size=100) == 0

    ended_rm_id = demo_uuid("roadmap:ended_math8")
    tutor1 = _get_user(db_session, DEFAULT_TUTOR_EMAIL)
    with _capture_select_count(engine) as ended_selects:
        from app.schemas.progress_reports import ProgressReportQuery

        page = service.list_reports(tutor1.id, ended_rm_id, ProgressReportQuery())
    assert page.totalCount >= 0
    # Với lộ trình Ended, bỏ qua tải roadmap_plan_items.
    assert not any("roadmap_plan_items" in sql.lower() for sql in ended_selects)


async def test_nfr_02_route_auth_audit_role_guards_idor_and_lock(
    client: AsyncClient,
    db_session: Session,
    make_token: Callable[[UUID], str],
) -> None:
    """NFR-02: Mọi route bảo vệ đòi JWT, chặn Admin tự đăng ký, 403 sai vai trò, 404 chéo sở hữu."""
    seed_demo_data(db_session)
    users = _link_demo_accounts(db_session)
    db_session.commit()

    # 1) Kiểm tra tĩnh OpenAPI security trên mọi operation /api/* trừ POST /api/auth/register.
    openapi = app.openapi()
    unsecured = [
        (method.upper(), path)
        for path, methods in openapi["paths"].items()
        for method, op in methods.items()
        if method in ("get", "post", "put", "patch", "delete") and not op.get("security")
    ]
    assert unsecured == [("POST", "/api/auth/register")]

    # 2) Gọi động mọi GET /api/* không có Authorization header -> phải trả 401.
    for route in app.routes:
        if not isinstance(route, APIRoute) or not route.path.startswith("/api/"):
            continue
        resolved = re.sub(r"\{[^}]+\}", _DUMMY_UUID, route.path)
        if "GET" in route.methods:
            res = await client.get(resolved)
            assert res.status_code == 401, f"GET {resolved} cho qua khi thiếu token"

    # 3) Token hết hạn/sai chữ ký -> 401; chưa liên kết -> 404; Admin tự đăng ký -> 400.
    raw_token = make_token(users["tutor1"].auth_user_id)
    tutor_headers = {"Authorization": f"Bearer {raw_token}"}
    tampered = f"{raw_token[:-1]}{'A' if raw_token[-1] != 'A' else 'B'}"
    assert (
        await client.get("/api/auth/me", headers={"Authorization": f"Bearer {tampered}"})
    ).status_code == 401
    expired = make_token(users["tutor1"].auth_user_id, expires_in=timedelta(minutes=-5))
    assert (
        await client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"})
    ).status_code == 401

    unlinked_token = make_token(uuid4())
    assert (
        await client.get("/api/auth/me", headers={"Authorization": f"Bearer {unlinked_token}"})
    ).status_code == 404

    admin_reg = await client.post(
        "/api/auth/register",
        json={
            "role": "Admin",
            "fullName": "Admin Giả",
            "phone": "0909123456",
            "email": "fake.admin@example.com",
            "password": "Password123!",
            "acceptTerms": True,
        },
    )
    assert admin_reg.status_code == 400

    # 4) Ma trận 403 sai vai trò (D07).
    parent_headers = _auth(make_token, users["parent1"])
    admin_headers = _auth(make_token, users["admin"])
    tutor2_headers = _auth(make_token, users["tutor2"])
    parent2_headers = _auth(make_token, users["parent2"])

    role_forbidden_cases: list[tuple[str, str, dict[str, str], dict[str, Any] | None]] = [
        ("GET", "/api/admin/dashboard", tutor_headers, None),
        ("GET", "/api/admin/dashboard", parent_headers, None),
        ("GET", "/api/tutor-profiles", parent_headers, None),
        ("GET", "/api/tutor-profiles/mine", parent_headers, None),
        ("GET", "/api/tutor-profiles/mine", admin_headers, None),
        ("GET", "/api/students/mine", tutor_headers, None),
        ("GET", "/api/tutor-requests/mine", tutor_headers, None),
        ("GET", "/api/tutor-requests/search", parent_headers, None),
        (
            "POST",
            f"/api/tutor-profiles/{demo_uuid('profile:tutor1:pending')}/approve",
            tutor_headers,
            None,
        ),
        (
            "POST",
            f"/api/learning-roadmaps/{demo_uuid('roadmap:pending_prog')}/approve",
            tutor_headers,
            None,
        ),
        (
            "POST",
            f"/api/tuition-invoices/{demo_uuid('invoice:math:curr_unpaid')}/payments",
            tutor_headers,
            {"method": "Cash", "transactionCode": None},
        ),
        (
            "POST",
            f"/api/tuition-invoices/{demo_uuid('invoice:math:prev_paid_unconfirmed')}/confirm-payment",
            parent_headers,
            None,
        ),
    ]
    for method, url, headers, payload in role_forbidden_cases:
        resp = await client.request(method, url, headers=headers, json=payload)
        assert resp.status_code == 403, f"{method} {url} trả {resp.status_code} thay vì 403"

    # 5) Ma trận 404 IDOR truy cập chéo tài nguyên người khác (D07).
    prof_id = demo_uuid("profile:tutor1:approved")
    pend_req_id = demo_uuid("request:p1:pending_eng")
    rec_req_id = demo_uuid("request:p1:recruiting_phys")
    app_id = demo_uuid("app:hired_math:t1")
    rm_id = demo_uuid("roadmap:active_math")
    inv_id = demo_uuid("invoice:math:curr_unpaid")
    conv_id = demo_uuid("conv:app:hired_math:t1")
    viol_tutor_id = demo_uuid("report:submitted:t1_vs_p1")
    viol_parent_id = demo_uuid("report:need_evidence:p2_vs_t2")
    notif_id = demo_uuid("notif:5")

    # Bảo đảm mọi bản ghi mục tiêu thực sự tồn tại trong DB để 404 phản ánh đúng kiểm tra sở hữu.
    assert db_session.get(TutorProfile, prof_id) is not None
    assert db_session.get(TutorRequest, pend_req_id) is not None
    assert db_session.get(TutorRequest, rec_req_id) is not None
    assert db_session.get(TutorApplication, app_id) is not None
    assert db_session.get(LearningRoadmap, rm_id) is not None
    assert db_session.get(TuitionInvoice, inv_id) is not None
    assert db_session.get(Conversation, conv_id) is not None
    assert db_session.get(ViolationReport, viol_tutor_id) is not None
    assert db_session.get(ViolationReport, viol_parent_id) is not None
    assert db_session.get(Notification, notif_id) is not None

    idor_cases: list[tuple[str, str, dict[str, str], dict[str, Any] | None]] = [
        ("GET", f"/api/tutor-profiles/{prof_id}", tutor2_headers, None),
        ("GET", f"/api/tutor-requests/{pend_req_id}", parent2_headers, None),
        ("GET", f"/api/tutor-requests/{rec_req_id}/applications", parent2_headers, None),
        ("GET", f"/api/tutor-applications/{app_id}", tutor2_headers, None),
        ("GET", f"/api/learning-roadmaps/{rm_id}", tutor2_headers, None),
        ("GET", f"/api/learning-roadmaps/{rm_id}", parent2_headers, None),
        ("GET", f"/api/learning-roadmaps/{rm_id}/sessions", tutor2_headers, None),
        ("GET", f"/api/tuition-invoices/{inv_id}", tutor2_headers, None),
        ("GET", f"/api/tuition-invoices/{inv_id}", parent2_headers, None),
        ("GET", f"/api/conversations/{conv_id}", tutor2_headers, None),
        ("GET", f"/api/conversations/{conv_id}", parent2_headers, None),
        ("GET", f"/api/violation-reports/{viol_tutor_id}", tutor2_headers, None),
        ("GET", f"/api/violation-reports/{viol_tutor_id}", parent2_headers, None),
        ("GET", f"/api/violation-reports/{viol_parent_id}", parent_headers, None),
        ("GET", f"/api/violation-reports/{viol_parent_id}", tutor_headers, None),
        ("POST", f"/api/notifications/{notif_id}/read", tutor2_headers, None),
    ]
    for method, url, headers, payload in idor_cases:
        resp = await client.request(method, url, headers=headers, json=payload)
        assert resp.status_code == 404, f"IDOR {method} {url} trả {resp.status_code} thay vì 404"
        body_text = resp.text.lower()
        assert "password" not in body_text
        assert "traceback" not in body_text

    # 6) Server bỏ qua trường nhạy cảm gửi thừa (status, tutorId) khi tạo hồ sơ (KB-NFR-09).
    mass_assign_resp = await client.post(
        "/api/tutor-profiles",
        headers=tutor_headers,
        json={
            "title": "Hồ sơ kiểm tra chống gán trường nội bộ",
            "subjectIds": [1],
            "educationLevel": "UpperSecondary",
            "teachingMode": "Online",
            "province": "TP. Hồ Chí Minh",
            "teachingWards": [],
            "expectedFeePerSession": 200_000,
            "description": "Kiểm tra server bỏ qua status và tutorId gửi kèm.",
            "status": "Approved",
            "tutorId": str(users["tutor2"].id),
        },
    )
    assert mass_assign_resp.status_code == 201
    created_prof = mass_assign_resp.json()["data"]
    assert created_prof["status"] == "Draft"
    assert (
        await client.get(f"/api/tutor-profiles/{created_prof['id']}", headers=tutor2_headers)
    ).status_code == 404

    # 7) Khóa tài khoản (is_active=False) có hiệu lực ngay ở request kế tiếp (401).
    users["tutor2"].is_active = False
    db_session.commit()
    locked_resp = await client.get("/api/auth/me", headers=tutor2_headers)
    assert locked_resp.status_code == 401


async def test_nfr_03_duplicate_prevention_state_consistency_and_billing_invariant(
    client: AsyncClient,
    db_session: Session,
    make_token: Callable[[UUID], str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """NFR-03: Chặn ghi trùng/lặp trạng thái (409), học phí chỉ tính Completed."""
    seed_demo_data(db_session)
    users = _link_demo_accounts(db_session)
    db_session.commit()

    tutor_headers = _auth(make_token, users["tutor1"])
    tutor2_headers = _auth(make_token, users["tutor2"])
    parent_headers = _auth(make_token, users["parent1"])

    # 1) Hồ sơ đã PendingReview không thể submit lần nữa -> 409.
    res = await client.post(
        f"/api/tutor-profiles/{demo_uuid('profile:tutor1:pending')}/submit",
        headers=tutor_headers,
    )
    assert res.status_code == 409

    # 2) Nộp đơn tuyển dụng lên một yêu cầu không được trùng (409) & rút đơn kép (409).
    subject = db_session.scalar(select(Subject).order_by(Subject.id.asc()))
    assert subject is not None
    open_req_id = uuid4()
    now = datetime(2026, 12, 12, 9, 0, tzinfo=timezone.utc)
    db_session.add(
        TutorRequest(
            id=open_req_id,
            parent_id=users["parent1"].id,
            student_id=demo_uuid("student:p1:1"),
            subject_id=subject.id,
            title="Cần gia sư Toán lớp 11 ôn cuối kỳ",
            education_level="UpperSecondary",
            teaching_mode="Online",
            province=None,
            ward=None,
            ward_key=None,
            address=None,
            sessions_per_week=2,
            min_fee=200_000,
            max_fee=250_000,
            requirements="Hệ thống hóa bài tập đại số và hình học.",
            status="Recruiting",
            expires_at=datetime(2027, 2, 1, 0, 0, tzinfo=timezone.utc),
            submitted_at=now,
            reviewed_by=users["admin"].id,
            reviewed_at=now,
            created_at=now,
            updated_at=now,
        )
    )
    db_session.commit()

    apply_body = {
        "requestId": str(open_req_id),
        "profileId": str(demo_uuid("profile:tutor1:approved")),
        "introduction": "Em đã chuẩn bị đầy đủ bộ đề ôn tập học kỳ 1 theo sách mới.",
    }
    first_apply = await client.post(
        "/api/tutor-applications", headers=tutor_headers, json=apply_body
    )
    assert first_apply.status_code == 201, first_apply.text
    created_app_id = first_apply.json()["data"]["id"]
    dup_apply = await client.post("/api/tutor-applications", headers=tutor_headers, json=apply_body)
    assert dup_apply.status_code == 409

    # Mời dạy thử không hợp lệ khi đã gửi lời mời (409) cho ứng viên tutor2.
    trial_app = await client.post(
        "/api/tutor-applications",
        headers=tutor2_headers,
        json={
            "requestId": str(open_req_id),
            "profileId": str(demo_uuid("profile:tutor2:approved")),
            "introduction": "Em có kinh nghiệm luyện thi học sinh lớp 11 online nhiều năm.",
        },
    )
    assert trial_app.status_code == 201
    trial_app_id = trial_app.json()["data"]["id"]
    trial_payload = {"trialScheduledAtUtc": "2027-01-10T12:00:00Z", "trialNote": "Dạy thử 30 phút."}
    assert (
        await client.post(
            f"/api/tutor-applications/{trial_app_id}/invite-trial",
            headers=parent_headers,
            json=trial_payload,
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/tutor-applications/{trial_app_id}/invite-trial",
            headers=parent_headers,
            json=trial_payload,
        )
    ).status_code == 409

    # Rút đơn kép -> 409.
    assert (
        await client.post(
            f"/api/tutor-applications/{created_app_id}/withdraw", headers=tutor_headers
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/tutor-applications/{created_app_id}/withdraw", headers=tutor_headers
        )
    ).status_code == 409

    # Tuyển ứng viên còn lại lần đầu 200, tuyển lặp lại chính ứng viên đó -> 409.
    assert (
        await client.post(
            f"/api/tutor-applications/{trial_app_id}/hire", headers=parent_headers
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/tutor-applications/{trial_app_id}/hire", headers=parent_headers
        )
    ).status_code == 409

    # 3) Lộ trình Active không thể approve lại hay request-changes -> 409.
    active_rm_id = demo_uuid("roadmap:active_math")
    assert (
        await client.post(f"/api/learning-roadmaps/{active_rm_id}/approve", headers=parent_headers)
    ).status_code == 409
    assert (
        await client.post(
            f"/api/learning-roadmaps/{active_rm_id}/request-changes",
            headers=parent_headers,
            json={"feedback": "Muốn chỉnh lại giờ học tuần sau."},
        )
    ).status_code == 409

    # 4) Xác nhận buổi học kép -> 409; ghi nhận lại buổi đã Completed -> 409.
    pending_sess_id = demo_uuid("session:math:pending_confirm")
    assert (
        await client.post(f"/api/class-sessions/{pending_sess_id}/confirm", headers=parent_headers)
    ).status_code == 200
    assert (
        await client.post(f"/api/class-sessions/{pending_sess_id}/confirm", headers=parent_headers)
    ).status_code == 409
    assert (
        await client.post(
            f"/api/class-sessions/{demo_uuid('session:math:completed_curr_1')}/record",
            headers=tutor_headers,
            json={
                "taughtContent": "Ôn tập kiến thức đại số nâng cao và giải đề.",
                "homework": "Làm 5 bài tập về nhà.",
                "understandingLevel": 4,
                "tutorNote": "Tiếp thu ổn.",
            },
        )
    ).status_code == 409

    # 5) Ghi nhận thanh toán kép & xác nhận thanh toán kép -> 409.
    unpaid_inv_id = demo_uuid("invoice:math:curr_unpaid")
    pay_body = {"method": "BankTransfer", "transactionCode": "FT20261220999"}
    assert (
        await client.post(
            f"/api/tuition-invoices/{unpaid_inv_id}/payments", headers=parent_headers, json=pay_body
        )
    ).status_code == 201
    assert (
        await client.post(
            f"/api/tuition-invoices/{unpaid_inv_id}/payments", headers=parent_headers, json=pay_body
        )
    ).status_code == 409
    assert (
        await client.post(
            f"/api/tuition-invoices/{unpaid_inv_id}/confirm-payment", headers=tutor_headers
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/tuition-invoices/{unpaid_inv_id}/confirm-payment", headers=tutor_headers
        )
    ).status_code == 409

    # 6) Bất biến học phí: chỉ tính buổi Completed, bỏ qua trạng thái khác, worker idempotent.
    billing_req_id = uuid4()
    billing_app_id = uuid4()
    billing_rm_id = uuid4()
    db_session.add(
        TutorRequest(
            id=billing_req_id,
            parent_id=users["parent1"].id,
            student_id=demo_uuid("student:p1:1"),
            subject_id=subject.id,
            title="Kiểm bất biến tính học phí tháng",
            education_level="UpperSecondary",
            teaching_mode="Online",
            province=None,
            ward=None,
            ward_key=None,
            address=None,
            sessions_per_week=2,
            min_fee=250_000,
            max_fee=250_000,
            requirements="Đảm bảo tính đúng số buổi Completed.",
            status="Hired",
            expires_at=datetime(2027, 2, 1, 0, 0, tzinfo=timezone.utc),
            submitted_at=now,
            reviewed_by=users["admin"].id,
            reviewed_at=now,
            created_at=now,
            updated_at=now,
        )
    )
    db_session.flush()
    db_session.add(
        TutorApplication(
            id=billing_app_id,
            request_id=billing_req_id,
            tutor_id=users["tutor1"].id,
            profile_id=demo_uuid("profile:tutor1:approved"),
            introduction="Em nhận dạy đúng lịch tuần để kiểm chứng học phí.",
            status="Hired",
            created_at=now,
            updated_at=now,
        )
    )
    db_session.flush()
    db_session.add(
        LearningRoadmap(
            id=billing_rm_id,
            application_id=billing_app_id,
            tutor_id=users["tutor1"].id,
            parent_id=users["parent1"].id,
            student_id=demo_uuid("student:p1:1"),
            subject_id=subject.id,
            goal="Kiểm bất biến hóa đơn hàng tháng chỉ đếm Completed.",
            schedule_slots=[{"dayOfWeek": 2, "startTime": "19:00", "endTime": "20:30"}],
            schedule_note=None,
            fee_per_session=250_000,
            start_date=date(2026, 9, 1),
            end_date=date(2027, 3, 1),
            sessions_generated_through=None,
            status="Active",
            parent_feedback=None,
            submitted_at=now,
            approved_at=now,
            created_at=now,
            updated_at=now,
        )
    )
    db_session.flush()
    db_session.add(
        RoadmapPlanItem(
            id=uuid4(),
            roadmap_id=billing_rm_id,
            week_number=1,
            planned_content="Chuyên đề 1 bất biến học phí",
            planned_sessions=2,
            is_done=True,
        )
    )
    oct_statuses = (
        "Completed",
        "Completed",
        "PendingConfirm",
        "Disputed",
        "Cancelled",
        "Scheduled",
    )
    for idx, st in enumerate(oct_statuses):
        s_start = datetime(2026, 9, 2, 12, 0, tzinfo=timezone.utc) + timedelta(days=idx)
        is_recorded = st in ("Completed", "PendingConfirm", "Disputed")
        db_session.add(
            ClassSession(
                id=uuid4(),
                roadmap_id=billing_rm_id,
                scheduled_start_at=s_start,
                scheduled_end_at=s_start + timedelta(minutes=90),
                status=st,
                taught_content=(
                    "Nội dung buổi học kiểm tra học phí" if is_recorded else None
                ),
                homework=None,
                understanding_level=4 if is_recorded else None,
                recorded_at=s_start if is_recorded else None,
                confirmed_at=s_start if st == "Completed" else None,
                dispute_reason="Chờ đối soát thời lượng" if st == "Disputed" else None,
                created_at=now,
                updated_at=now,
            )
        )
    db_session.commit()

    notifications = NotificationService(NotificationRepository(db_session), LoggingEmailSender())
    billing_svc = TuitionBillingService(TuitionInvoiceRepository(db_session), notifications)
    monkeypatch.setattr(
        "app.services.tuition_billing.utc_now",
        lambda: datetime(2026, 10, 5, 8, 0, tzinfo=timezone.utc),
    )

    billing_svc.generate_monthly_invoices(batch_size=100)
    db_session.commit()
    billing_inv = db_session.scalar(
        select(TuitionInvoice).where(
            TuitionInvoice.roadmap_id == billing_rm_id,
            TuitionInvoice.period_month == date(2026, 9, 1),
        )
    )
    assert billing_inv is not None
    assert billing_inv.session_count == 2
    assert billing_inv.amount == 500_000

    # Chạy lại cùng chu kỳ không sinh thêm hóa đơn cho lộ trình vừa tạo.
    billing_svc.generate_monthly_invoices(batch_size=100)
    db_session.commit()
    inv_count = db_session.scalar(
        select(func.count(TuitionInvoice.id)).where(
            TuitionInvoice.roadmap_id == billing_rm_id,
            TuitionInvoice.period_month == date(2026, 9, 1),
        )
    )
    assert inv_count == 1
