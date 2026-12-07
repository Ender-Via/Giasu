from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier, Event
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import as_utc_or_none, utc_now
from app.core.constants import NotificationType
from app.core.email_sender import LoggingEmailSender
from app.db.models import (
    AuditLog,
    Notification,
    Parent,
    Student,
    Subject,
    Tutor,
    TutorApplication,
    TutorProfile,
    TutorRequest,
)
from app.repositories.notifications import NotificationRepository
from app.repositories.request_expiry import RequestExpiryRepository
from app.services.notifications import NotificationService
from app.services.request_expiry import RequestExpiryService
from app.worker.jobs import PeriodicJob, build_default_jobs
from app.worker.runner import DEFAULT_POLL_SECONDS, main, run_due_jobs, run_worker_loop

pytestmark = pytest.mark.anyio
REQUESTS = "/api/tutor-requests"


@pytest.fixture
def add_account(db_session: Session, add_user, make_token):
    def create(role_id: int, *, active: bool = True):
        auth_id = uuid4()
        user = add_user(auth_user_id=auth_id, role_id=role_id, is_active=active)
        if role_id == 2:
            db_session.add(Tutor(user_id=user.id, phone="0912345678"))
        if role_id == 3:
            db_session.add(Parent(user_id=user.id, phone="0912345678"))
        db_session.commit()
        return user, {"Authorization": f"Bearer {make_token(auth_id)}"}

    return create


@pytest.fixture
def parent(add_account):
    return add_account(3)


@pytest.fixture
def subject(db_session: Session):
    item = Subject(id=1, name="Toán")
    db_session.add(item)
    db_session.commit()
    return item


@pytest.fixture
def request_body(db_session: Session, parent, subject: Subject):
    user, _ = parent
    student = Student(
        parent_id=user.id, full_name="Nguyễn Minh An", grade_level=11, created_at=utc_now()
    )
    db_session.add(student)
    db_session.commit()
    return {
        "studentId": str(student.id),
        "subjectId": subject.id,
        "title": "Tìm gia sư Toán 11",
        "educationLevel": "UpperSecondary",
        "teachingMode": "Offline",
        "province": "TP. Hồ Chí Minh",
        "ward": "Phường Bến Thành",
        "address": "10 Đường A",
        "sessionsPerWeek": 2,
        "minFee": 150_000,
        "maxFee": 250_000,
        "requirements": "Dạy tối thứ 3 và thứ 6.",
    }


async def _create_request(client: AsyncClient, account, body: dict) -> dict:
    response = await client.post(REQUESTS, headers=account[1], json=body)
    assert response.status_code == 201, response.text
    return response.json()["data"]


def _seed_tutor_application(
    db_session: Session, add_account, request: TutorRequest, status: str = "Pending"
) -> TutorApplication:
    tutor_user, _ = add_account(2)
    now = utc_now()
    profile = TutorProfile(
        id=uuid4(),
        tutor_id=tutor_user.id,
        title="Hồ sơ gia sư Toán",
        description="Kinh nghiệm 2 năm.",
        education_level="UpperSecondary",
        teaching_mode="Offline",
        province="TP. Hồ Chí Minh",
        teaching_wards=["Phường Bến Thành"],
        expected_fee_per_session=200_000,
        status="Approved",
        availability="Accepting",
        is_default=True,
        created_at=now,
        updated_at=now,
    )
    db_session.add(profile)
    db_session.flush()
    application = TutorApplication(
        id=uuid4(),
        request_id=request.id,
        tutor_id=tutor_user.id,
        profile_id=profile.id,
        introduction="Xin ứng tuyển.",
        status=status,
        created_at=now,
        updated_at=now,
    )
    db_session.add(application)
    db_session.commit()
    return application


async def test_ac_request_11_nhac_tin_den_han_dung_mot_lan(  # AC-REQUEST-11, FR-35, D15
    client: AsyncClient,
    db_session: Session,
    add_account,
    parent,
    request_body: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc)
    other_parent = add_account(3)
    other_student = Student(
        parent_id=other_parent[0].id, full_name="Trần Bảo", grade_level=10, created_at=now
    )
    db_session.add(other_student)
    db_session.commit()

    t1_data = await _create_request(client, parent, request_body)
    t2_data = await _create_request(client, parent, request_body)
    t3_data = await _create_request(
        client, other_parent, {**request_body, "studentId": str(other_student.id)}
    )
    t4_data = await _create_request(client, parent, request_body)

    t1 = db_session.get(TutorRequest, UUID(t1_data["id"]))
    t2 = db_session.get(TutorRequest, UUID(t2_data["id"]))
    t3 = db_session.get(TutorRequest, UUID(t3_data["id"]))
    t4 = db_session.get(TutorRequest, UUID(t4_data["id"]))
    assert t1 is not None and t2 is not None and t3 is not None and t4 is not None

    t1.status = "Recruiting"
    t1.expires_at = now - timedelta(hours=1)
    t1.expiry_reminded_at = None

    t2.status = "Recruiting"
    t2.expires_at = now + timedelta(days=5)
    t2.expiry_reminded_at = None

    t3.status = "Hired"
    t3.expires_at = now - timedelta(days=2)
    t3.expiry_reminded_at = None

    t4.status = "PendingReview"
    t4.expires_at = now - timedelta(days=1)
    db_session.commit()

    monkeypatch.setattr("app.services.request_expiry.utc_now", lambda: now)
    session_factory = sessionmaker(bind=db_session.bind, autoflush=False, expire_on_commit=False)

    first_run = run_due_jobs(
        build_default_jobs(),
        last_runs={},
        now_monotonic=100.0,
        session_factory=session_factory,
        email_sender=LoggingEmailSender(),
    )
    second_run = run_due_jobs(
        build_default_jobs(),
        last_runs={},
        now_monotonic=3700.0,
        session_factory=session_factory,
        email_sender=LoggingEmailSender(),
        force=True,
    )

    assert {r.name: r.processed for r in first_run}["request-expiry-reminder"] == 1
    assert all(r.succeeded for r in first_run)
    assert {r.name: r.processed for r in second_run}["request-expiry-reminder"] == 0
    assert all(r.succeeded and r.processed == 0 for r in second_run)

    db_session.expire_all()
    refreshed_t1 = db_session.get(TutorRequest, t1.id)
    refreshed_t2 = db_session.get(TutorRequest, t2.id)
    refreshed_t3 = db_session.get(TutorRequest, t3.id)
    assert refreshed_t1 is not None and refreshed_t2 is not None and refreshed_t3 is not None
    assert refreshed_t1.status == "Recruiting"
    assert refreshed_t1.expiry_reminded_at is not None
    assert refreshed_t2.expiry_reminded_at is None
    assert refreshed_t3.expiry_reminded_at is None

    notifications = list(
        db_session.scalars(
            select(Notification).where(Notification.type == NotificationType.REQUEST_EXPIRY)
        )
    )
    assert len(notifications) == 1
    assert notifications[0].recipient_id == parent[0].id
    assert notifications[0].link == "/parent/jobs?status=Recruiting"

    # Nhắc gia hạn không đổi trạng thái nên không tạo thêm bản ghi audit_logs ngoài bước tạo tin.
    audit_actions = list(
        db_session.scalars(select(AuditLog.action).where(AuditLog.entity == "TutorRequest"))
    )
    assert audit_actions == ["Create", "Create", "Create", "Create"]


async def test_khung_worker_chay_theo_chu_ky_va_co_lap_loi(db_session: Session) -> None:  # D15
    calls: list[str] = []

    def failing_job(db: Session, sender) -> int:
        del db, sender
        calls.append("fail")
        raise RuntimeError("Lỗi giả lập")

    def ok_job(db: Session, sender) -> int:
        del db, sender
        calls.append("ok")
        return 2

    jobs = (
        PeriodicJob(name="failing-job", interval_seconds=3600, handler=failing_job),
        PeriodicJob(name="ok-job", interval_seconds=3600, handler=ok_job),
    )
    session_factory = sessionmaker(bind=db_session.bind, autoflush=False, expire_on_commit=False)
    last_runs: dict[str, float] = {}
    t0 = 1000.0

    first = run_due_jobs(
        jobs,
        last_runs=last_runs,
        now_monotonic=t0,
        session_factory=session_factory,
        email_sender=LoggingEmailSender(),
    )
    too_soon = run_due_jobs(
        jobs,
        last_runs=last_runs,
        now_monotonic=t0 + 1800.0,
        session_factory=session_factory,
        email_sender=LoggingEmailSender(),
    )
    after_hour = run_due_jobs(
        jobs,
        last_runs=last_runs,
        now_monotonic=t0 + 3600.0,
        session_factory=session_factory,
        email_sender=LoggingEmailSender(),
    )

    assert DEFAULT_POLL_SECONDS == 60
    assert [(r.name, r.succeeded, r.processed) for r in first] == [
        ("failing-job", False, 0),
        ("ok-job", True, 2),
    ]
    assert too_soon == []
    assert len(after_hour) == 2
    assert calls == ["fail", "ok", "fail", "ok"]

    with pytest.raises(SystemExit):
        main(["--poll-seconds", "0"])

    stop_event = Event()

    def stop_after_one_tick(db: Session, sender) -> int:
        del db, sender
        stop_event.set()
        return 1

    run_worker_loop(
        jobs=(PeriodicJob(name="one-shot", interval_seconds=3600, handler=stop_after_one_tick),),
        poll_seconds=1,
        stop_event=stop_event,
        session_factory=session_factory,
        email_sender=LoggingEmailSender(),
    )
    assert stop_event.is_set()


async def test_nhac_tin_den_han_theo_batch_va_tuy_chon_email(  # FR-35, D15
    client: AsyncClient,
    db_session: Session,
    add_account,
    parent,
    request_body: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc)
    other_parent = add_account(3)
    other_student = Student(
        parent_id=other_parent[0].id, full_name="Phạm Bình", grade_level=8, created_at=now
    )
    db_session.add(other_student)
    db_session.commit()

    disable_email = await client.put(
        "/api/notification-preferences",
        headers=other_parent[1],
        json={"items": [{"type": NotificationType.REQUEST_EXPIRY, "emailEnabled": False}]},
    )
    assert disable_email.status_code == 200

    t1_data = await _create_request(client, parent, request_body)
    t2_data = await _create_request(
        client,
        other_parent,
        {**request_body, "studentId": str(other_student.id), "title": "Tìm gia sư Toán 8"},
    )
    for raw_id in (t1_data["id"], t2_data["id"]):
        row = db_session.get(TutorRequest, UUID(raw_id))
        assert row is not None
        row.status = "Recruiting"
        row.expires_at = now - timedelta(hours=2)
        row.expiry_reminded_at = None
    db_session.commit()

    sent_emails: list[UUID] = []

    class CaptureEmailSender:
        def send(
            self,
            *,
            recipient_id: UUID,
            recipient_email: str,
            notification_type: str,
            title: str,
            message: str,
            link: str | None = None,
        ) -> None:
            del recipient_email, notification_type, title, message, link
            sent_emails.append(recipient_id)

    monkeypatch.setattr("app.services.request_expiry.utc_now", lambda: now)
    service = RequestExpiryService(
        RequestExpiryRepository(db_session),
        NotificationService(NotificationRepository(db_session), CaptureEmailSender()),
    )

    assert service.remind_expired_requests(batch_size=1) == 2
    assert sent_emails == [parent[0].id]
    notifications = list(
        db_session.scalars(
            select(Notification).where(Notification.type == NotificationType.REQUEST_EXPIRY)
        )
    )
    assert {n.recipient_id for n in notifications} == {parent[0].id, other_parent[0].id}


async def test_ac_request_12_gia_han_tin_thanh_cong_va_chan_goi_lai(  # AC-REQUEST-12, FR-35, D33
    client: AsyncClient,
    db_session: Session,
    add_account,
    parent,
    request_body: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created = await _create_request(client, parent, request_body)
    request = db_session.get(TutorRequest, UUID(created["id"]))
    assert request is not None

    # 10:00 ngày 01/12/2026 giờ Việt Nam (UTC+7) = 03:00 UTC
    extend_time_utc = datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc)
    request.status = "Recruiting"
    request.expires_at = extend_time_utc - timedelta(minutes=1)
    request.expiry_reminded_at = extend_time_utc - timedelta(minutes=1)
    db_session.commit()

    app1 = _seed_tutor_application(db_session, add_account, request, "Pending")
    app2 = _seed_tutor_application(db_session, add_account, request, "Pending")

    monkeypatch.setattr("app.services.recruitment.utc_now", lambda: extend_time_utc)

    before_mine = await client.get(f"{REQUESTS}/mine", headers=parent[1])
    assert before_mine.status_code == 200
    assert before_mine.json()["data"]["items"][0]["canExtend"] is True

    extended = await client.post(f"{REQUESTS}/{request.id}/extend", headers=parent[1])
    assert extended.status_code == 200, extended.text
    extend_data = extended.json()["data"]
    assert extend_data == {
        "id": str(request.id),
        "status": "Recruiting",
        "expiresAtUtc": "2026-12-31T03:00:00Z",
        "canExtend": False,
    }

    after_mine = await client.get(f"{REQUESTS}/mine", headers=parent[1])
    assert after_mine.status_code == 200
    assert after_mine.json()["data"]["items"][0]["canExtend"] is False

    db_session.expire_all()
    refreshed = db_session.get(TutorRequest, request.id)
    assert refreshed is not None
    assert refreshed.status == "Recruiting"
    assert refreshed.expiry_reminded_at is None
    assert db_session.get(TutorApplication, app1.id).status == "Pending"  # type: ignore[union-attr]
    assert db_session.get(TutorApplication, app2.id).status == "Pending"  # type: ignore[union-attr]

    # Gia hạn không ghi audit_logs (chỉ có bản ghi Create ban đầu).
    audit_actions = list(
        db_session.scalars(select(AuditLog.action).where(AuditLog.entity_id == request.id))
    )
    assert audit_actions == ["Create"]

    extend_again = await client.post(f"{REQUESTS}/{request.id}/extend", headers=parent[1])
    assert extend_again.status_code == 409
    assert extend_again.json()["message"] == "Tin chưa đến hạn gia hạn."


async def test_ac_request_13_gia_han_sai_trang_thai_va_ngoai_pham_vi(  # AC-REQUEST-13, FR-35
    client: AsyncClient,
    db_session: Session,
    add_account,
    parent,
    request_body: dict,
) -> None:
    other_parent = add_account(3)
    tutor = add_account(2)
    admin = add_account(1)
    other_student = Student(
        parent_id=other_parent[0].id, full_name="Lê An", grade_level=9, created_at=utc_now()
    )
    db_session.add(other_student)
    db_session.commit()

    t1 = await _create_request(client, parent, request_body)
    t2 = await _create_request(client, parent, request_body)
    t3 = await _create_request(
        client, other_parent, {**request_body, "studentId": str(other_student.id)}
    )

    row1 = db_session.get(TutorRequest, UUID(t1["id"]))
    row2 = db_session.get(TutorRequest, UUID(t2["id"]))
    row3 = db_session.get(TutorRequest, UUID(t3["id"]))
    assert row1 is not None and row2 is not None and row3 is not None

    past = utc_now() - timedelta(days=1)
    row2.status = "Closed"
    row2.expires_at = past
    row3.status = "Recruiting"
    row3.expires_at = past
    db_session.commit()

    res_t1 = await client.post(f"{REQUESTS}/{row1.id}/extend", headers=parent[1])
    res_t2 = await client.post(f"{REQUESTS}/{row2.id}/extend", headers=parent[1])
    res_t3_other = await client.post(f"{REQUESTS}/{row3.id}/extend", headers=parent[1])
    res_t3_tutor = await client.post(f"{REQUESTS}/{row3.id}/extend", headers=tutor[1])
    res_t3_admin = await client.post(f"{REQUESTS}/{row3.id}/extend", headers=admin[1])

    assert res_t1.status_code == 409
    assert res_t1.json()["message"] == "Chỉ gia hạn được tin đang tuyển."
    assert res_t2.status_code == 409
    assert res_t2.json()["message"] == "Chỉ gia hạn được tin đang tuyển."
    assert res_t3_other.status_code == 404
    assert res_t3_other.json()["message"] == "Không tìm thấy tin."
    assert res_t3_tutor.status_code == 403
    assert res_t3_admin.status_code == 403

    db_session.expire_all()
    assert db_session.get(TutorRequest, row1.id).expires_at is None  # type: ignore[union-attr]
    assert as_utc_or_none(db_session.get(TutorRequest, row2.id).expires_at) == past  # type: ignore[union-attr]
    assert as_utc_or_none(db_session.get(TutorRequest, row3.id).expires_at) == past  # type: ignore[union-attr]


async def test_dieu_chinh_tin_va_admin_duyet_lai_dat_lai_moc_nhac(  # FR-35, D33
    client: AsyncClient,
    db_session: Session,
    add_account,
    parent,
    request_body: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin = add_account(1)
    created = await _create_request(client, parent, request_body)
    request = db_session.get(TutorRequest, UUID(created["id"]))
    assert request is not None

    past = utc_now() - timedelta(days=1)
    request.status = "Recruiting"
    request.expires_at = past
    request.expiry_reminded_at = past
    db_session.commit()

    edited = await client.put(
        f"{REQUESTS}/{request.id}",
        headers=parent[1],
        json={**request_body, "maxFee": 300_000},
    )
    assert edited.status_code == 200
    assert edited.json()["data"]["status"] == "PendingReview"
    assert edited.json()["data"]["expiresAtUtc"] is None
    assert edited.json()["data"]["canExtend"] is False

    db_session.expire_all()
    refreshed = db_session.get(TutorRequest, request.id)
    assert refreshed is not None
    assert refreshed.expiry_reminded_at is None

    # Giả lập còn sót mốc nhắc cũ ở DB rồi Admin duyệt lại -> vẫn phải xóa expiry_reminded_at.
    refreshed.expiry_reminded_at = past
    db_session.commit()
    reapproved_at = datetime(2026, 12, 2, 3, tzinfo=timezone.utc)
    monkeypatch.setattr("app.services.admin_review.utc_now", lambda: reapproved_at)
    approved = await client.post(f"{REQUESTS}/{request.id}/approve", headers=admin[1])
    assert approved.status_code == 200
    db_session.expire_all()
    after_approve = db_session.get(TutorRequest, request.id)
    assert after_approve is not None
    assert after_approve.status == "Recruiting"
    assert as_utc_or_none(after_approve.expires_at) == reapproved_at + timedelta(days=30)
    assert after_approve.expiry_reminded_at is None


async def test_nhac_tin_den_han_dong_thoi_chi_gui_mot_thong_bao(  # NFR-03, D15
    client: AsyncClient, db_session: Session, parent, request_body: dict
) -> None:
    if db_session.bind.dialect.name != "postgresql":
        pytest.skip("Cần PostgreSQL để kiểm khóa hàng khi worker chạy đồng thời.")

    created = await _create_request(client, parent, request_body)
    request = db_session.get(TutorRequest, UUID(created["id"]))
    assert request is not None
    request.status = "Recruiting"
    request.expires_at = utc_now() - timedelta(hours=1)
    request.expiry_reminded_at = None
    db_session.commit()

    barrier = Barrier(2, timeout=5)

    def run_worker() -> int:
        with Session(db_session.bind, autoflush=False, expire_on_commit=False) as session:
            service = RequestExpiryService(
                RequestExpiryRepository(session),
                NotificationService(NotificationRepository(session), LoggingEmailSender()),
            )
            barrier.wait()
            return service.remind_expired_requests()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [pool.submit(run_worker) for _ in range(2)]
        assert sorted(future.result(timeout=10) for future in results) == [0, 1]

    notifications = list(
        db_session.scalars(
            select(Notification).where(Notification.type == NotificationType.REQUEST_EXPIRY)
        )
    )
    assert len(notifications) == 1
