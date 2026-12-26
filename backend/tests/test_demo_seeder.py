from datetime import datetime, timezone
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import (
    LearningRoadmap,
    Notification,
    Review,
    Student,
    TuitionInvoice,
    TutorProfile,
    TutorRequest,
    User,
    ViolationReport,
)
from app.demo.__main__ import main as demo_cli
from app.demo.seeder import (
    DEFAULT_ADMIN_EMAIL,
    DEFAULT_PARENT_EMAIL,
    DEFAULT_TUTOR_EMAIL,
    _ensure_local_auth_user,
    demo_uuid,
    reset_demo_data,
    seed_demo_data,
)

pytestmark = pytest.mark.anyio


async def test_demo_seeder_idempotent_reset_and_full_3_role_apis(
    client: AsyncClient,
    db_session: Session,
    make_token,  # type: ignore[no-untyped-def]
) -> None:
    # Giữ được tài khoản test có sẵn nếu DB đã có auth_user_id từ Supabase.
    existing_tutor_auth = uuid4()
    unrelated_auth = uuid4()
    _ensure_local_auth_user(db_session, existing_tutor_auth)
    _ensure_local_auth_user(db_session, unrelated_auth)
    db_session.add(
        User(
            id=uuid4(),
            auth_user_id=existing_tutor_auth,
            role_id=2,
            full_name="Gia sư đã đăng ký trước",
            login_identifier=DEFAULT_TUTOR_EMAIL,
            is_active=True,
            token_version=0,
            created_at=datetime(2026, 11, 1, 0, 0, tzinfo=timezone.utc),
        )
    )
    unrelated_user = User(
        id=uuid4(),
        auth_user_id=unrelated_auth,
        role_id=3,
        full_name="Phụ huynh ngoài bộ demo",
        login_identifier="real.parent@example.com",
        is_active=True,
        token_version=0,
        created_at=datetime(2026, 11, 1, 0, 0, tzinfo=timezone.utc),
    )
    db_session.add(unrelated_user)
    db_session.commit()

    first = seed_demo_data(db_session)
    assert first.users_linked == 8
    assert first.tutor_profiles == 6
    assert first.tutor_requests == 13
    assert first.roadmaps == 8

    # Idempotent: gọi lại lần hai không sinh lỗi trùng và không nhân đôi bản ghi.
    second = seed_demo_data(db_session)
    assert second == first

    tutor_user = db_session.scalar(
        select(User).where(User.login_identifier == DEFAULT_TUTOR_EMAIL)
    )
    parent_user = db_session.scalar(
        select(User).where(User.login_identifier == DEFAULT_PARENT_EMAIL)
    )
    admin_user = db_session.scalar(
        select(User).where(User.login_identifier == DEFAULT_ADMIN_EMAIL)
    )
    assert tutor_user is not None and tutor_user.auth_user_id == existing_tutor_auth
    assert parent_user is not None and parent_user.auth_user_id is None
    assert admin_user is not None

    parent_auth = uuid4()
    admin_auth = uuid4()
    _ensure_local_auth_user(db_session, parent_auth)
    _ensure_local_auth_user(db_session, admin_auth)
    parent_user.auth_user_id = parent_auth
    admin_user.auth_user_id = admin_auth
    db_session.commit()

    def token_headers(sub) -> dict[str, str]:  # type: ignore[no-untyped-def]
        return {"Authorization": f"Bearer {make_token(sub)}"}

    # 1. Vai trò Gia sư
    me_t = await client.get("/api/auth/me", headers=token_headers(tutor_user.auth_user_id))
    assert me_t.status_code == 200
    assert me_t.json()["data"]["role"] == "Tutor"

    t_profiles = await client.get(
        "/api/tutor-profiles/mine", headers=token_headers(tutor_user.auth_user_id)
    )
    assert t_profiles.status_code == 200
    assert len(t_profiles.json()["data"]) == 4

    t_search = await client.get(
        "/api/tutor-requests/search", headers=token_headers(tutor_user.auth_user_id)
    )
    assert t_search.status_code == 200
    assert t_search.json()["data"]["totalCount"] >= 2

    t_apps = await client.get(
        "/api/tutor-applications/mine", headers=token_headers(tutor_user.auth_user_id)
    )
    assert t_apps.status_code == 200
    assert t_apps.json()["data"]["totalCount"] >= 4

    t_conv = await client.get(
        "/api/conversations/mine", headers=token_headers(tutor_user.auth_user_id)
    )
    assert t_conv.status_code == 200
    assert t_conv.json()["data"]["totalCount"] >= 2

    t_roadmaps = await client.get(
        "/api/learning-roadmaps/mine", headers=token_headers(tutor_user.auth_user_id)
    )
    assert t_roadmaps.status_code == 200
    assert t_roadmaps.json()["data"]["totalCount"] == 3

    active_rm_id = str(demo_uuid("roadmap:active_math"))
    t_sessions = await client.get(
        f"/api/learning-roadmaps/{active_rm_id}/sessions",
        headers=token_headers(tutor_user.auth_user_id),
    )
    assert t_sessions.status_code == 200
    assert t_sessions.json()["data"]["totalCount"] == 7

    t_assess = await client.get(
        f"/api/learning-roadmaps/{active_rm_id}/assessments",
        headers=token_headers(tutor_user.auth_user_id),
    )
    assert t_assess.status_code == 200
    assert t_assess.json()["data"]["summary"]["count"] == 3

    t_reports = await client.get(
        f"/api/learning-roadmaps/{active_rm_id}/progress-reports",
        headers=token_headers(tutor_user.auth_user_id),
    )
    assert t_reports.status_code == 200
    assert t_reports.json()["data"]["totalCount"] == 2

    t_invoices = await client.get(
        "/api/tuition-invoices/mine", headers=token_headers(tutor_user.auth_user_id)
    )
    assert t_invoices.status_code == 200
    assert t_invoices.json()["data"]["totalCount"] == 3

    t_rep = await client.get(
        "/api/reputation/me", headers=token_headers(tutor_user.auth_user_id)
    )
    assert t_rep.status_code == 200
    assert t_rep.json()["data"]["reviewCount"] == 2

    t_notifs = await client.get(
        "/api/notifications", headers=token_headers(tutor_user.auth_user_id)
    )
    assert t_notifs.status_code == 200
    assert t_notifs.json()["data"]["totalCount"] >= 4

    # 2. Vai trò Phụ huynh
    p_students = await client.get(
        "/api/students/mine", headers=token_headers(parent_user.auth_user_id)
    )
    assert p_students.status_code == 200
    assert len(p_students.json()["data"]) == 2

    p_reqs = await client.get(
        "/api/tutor-requests/mine", headers=token_headers(parent_user.auth_user_id)
    )
    assert p_reqs.status_code == 200
    assert p_reqs.json()["data"]["totalCount"] == 7

    p_cands = await client.get(
        f"/api/tutor-requests/{demo_uuid('request:p1:recruiting_phys')}/applications",
        headers=token_headers(parent_user.auth_user_id),
    )
    assert p_cands.status_code == 200
    assert p_cands.json()["data"]["totalCount"] == 2

    p_reviews = await client.get(
        f"/api/learning-roadmaps/{demo_uuid('roadmap:ended_math8')}/reviews",
        headers=token_headers(parent_user.auth_user_id),
    )
    assert p_reviews.status_code == 200
    assert p_reviews.json()["data"]["myReview"]["reply"] is not None

    # 3. Vai trò Admin
    a_dash = await client.get(
        "/api/admin/dashboard", headers=token_headers(admin_user.auth_user_id)
    )
    assert a_dash.status_code == 200
    queues = a_dash.json()["data"]["queue"]
    assert queues["pendingProfiles"] >= 2
    assert queues["pendingRequests"] >= 1
    assert queues["pendingVerifications"] >= 1
    assert queues["openViolationReports"] >= 2
    assert queues["openReputationFlags"] >= 1

    a_flags = await client.get(
        "/api/reputation-flags?status=Open",
        headers=token_headers(admin_user.auth_user_id),
    )
    assert a_flags.status_code == 200
    assert a_flags.json()["data"]["items"][0]["tutor"]["oneStarCount"] == 2

    a_violations = await client.get(
        "/api/violation-reports?status=Submitted",
        headers=token_headers(admin_user.auth_user_id),
    )
    assert a_violations.status_code == 200
    assert a_violations.json()["data"]["totalCount"] >= 1

    # Reset sạch dữ liệu demo nhưng vẫn giữ tài khoản ngoài bộ demo và tài khoản test sẵn có.
    reset_demo_data(db_session)
    assert db_session.scalar(select(func.count(LearningRoadmap.id))) == 0
    assert db_session.scalar(select(func.count(TutorRequest.id))) == 0
    assert db_session.scalar(select(func.count(TutorProfile.id))) == 0
    assert db_session.scalar(select(func.count(Student.id))) == 0
    assert db_session.scalar(select(func.count(TuitionInvoice.id))) == 0
    assert db_session.scalar(select(func.count(Review.id))) == 0
    assert db_session.scalar(select(func.count(ViolationReport.id))) == 0
    assert db_session.scalar(select(func.count(Notification.id))) == 0
    assert db_session.get(User, unrelated_user.id) is not None
    assert (
        db_session.scalar(select(User).where(User.login_identifier == DEFAULT_TUTOR_EMAIL))
        is not None
    )

    # Seed --reset khôi phục trọn bộ lại bình thường.
    restored = seed_demo_data(db_session, reset_first=True)
    assert restored.roadmaps == 8
    assert callable(demo_cli)


async def test_demo_tuition_generate_pay_confirm(client, db_session, make_token, monkeypatch):
    now = datetime(2027, 1, 3, 12, tzinfo=timezone.utc)
    monkeypatch.setattr("app.demo.seeder.utc_now", lambda: now)
    monkeypatch.setattr("app.services.tuition_billing.utc_now", lambda: now)
    factory = sessionmaker(bind=db_session.bind, autoflush=False, expire_on_commit=False)
    monkeypatch.setattr("app.demo.__main__.SessionLocal", factory)
    assert demo_cli(["seed", "--prepare-tuition"]) == 0
    assert db_session.scalar(select(func.count(TuitionInvoice.id))) == 3
    assert demo_cli(["tuition"]) == demo_cli(["tuition"]) == 0
    assert db_session.scalar(select(func.count(TuitionInvoice.id))) == 4
    invoice = db_session.scalar(
        select(TuitionInvoice).where(
            TuitionInvoice.roadmap_id == demo_uuid("roadmap:active_math"),
            TuitionInvoice.status == "Unpaid",
        )
    )
    assert invoice.period_month.isoformat() == "2026-12-01"
    assert invoice.due_date.isoformat() == "2027-01-07"
    assert (invoice.session_count, invoice.amount) == (2, 440_000)

    def login(email):
        auth_id = uuid4()
        _ensure_local_auth_user(db_session, auth_id)
        user = db_session.scalar(select(User).where(User.login_identifier == email))
        user.auth_user_id = auth_id
        db_session.commit()
        return {"Authorization": f"Bearer {make_token(auth_id)}"}

    parent = login(DEFAULT_PARENT_EMAIL)
    tutor = login(DEFAULT_TUTOR_EMAIL)
    url = f"/api/tuition-invoices/{invoice.id}"
    detail = await client.get(url, headers=parent)
    assert len(detail.json()["data"]["completedSessions"]) == 2
    paid = await client.post(f"{url}/payments", headers=parent, json={"method": "Cash"})
    assert paid.status_code == 201
    assert paid.json()["data"]["amount"] == 440_000
    confirmed = await client.post(f"{url}/confirm-payment", headers=tutor)
    assert confirmed.status_code == 200
    assert confirmed.json()["data"]["confirmedByTutorAtUtc"]
    reset_demo_data(db_session)
    assert db_session.scalar(select(func.count(TuitionInvoice.id))) == 0
