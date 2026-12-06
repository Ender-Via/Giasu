from asyncio import gather
from datetime import datetime, timedelta, timezone
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    AuditLog,
    Notification,
    SavedTutorRequest,
    Student,
    TutorApplication,
    TutorProfile,
    TutorRequest,
)
from app.db.session import get_db
from app.main import app
from app.repositories.tutor_profiles import TutorProfileRepository

pytestmark = pytest.mark.anyio
SEARCH = "/api/tutor-requests/search"
SAVED = "/api/saved-tutor-requests"
APPLICATIONS = "/api/tutor-applications"
NOW = datetime(2026, 11, 28, 9, tzinfo=timezone.utc)
INTRO = "Tôi có kinh nghiệm dạy Toán và có thể dạy hai buổi mỗi tuần."


@pytest.fixture
def requests_factory(db_session, make_account, subjects):
    parent = make_account(3)
    student = Student(
        parent_id=parent.user_id, full_name="Học sinh Kiểm thử", grade_level=11, created_at=NOW
    )
    db_session.add(student)
    db_session.commit()

    def create(**overrides):
        data = {
            "parent_id": parent.user_id,
            "student_id": student.id,
            "subject_id": 1,
            "title": "Tin Toán lớp 11",
            "education_level": "UpperSecondary",
            "teaching_mode": "Offline",
            "province": "TP. Hồ Chí Minh",
            "ward": "Phường Bến Thành",
            "address": "Địa chỉ riêng của phụ huynh",
            "sessions_per_week": 2,
            "min_fee": 150_000,
            "max_fee": 250_000,
            "requirements": "Muốn học hai buổi một tuần.",
            "status": "Recruiting",
            "submitted_at": NOW,
            "reviewed_at": NOW,
            "created_at": NOW,
            "updated_at": NOW,
        }
        data.update(overrides)
        if data["teaching_mode"] == "Online":
            data.update(province=None, ward=None, address=None)
        request = TutorRequest(**data)
        db_session.add(request)
        db_session.commit()
        return request

    return parent, create


@pytest.fixture
def profile_factory(db_session, subjects):
    def create(tutor, **overrides):
        data = {
            "tutor_id": tutor.user_id,
            "title": "Hồ sơ dạy Toán THPT",
            "description": "Dạy Toán và Vật lý ở bậc THPT.",
            "education_level": "UpperSecondary",
            "teaching_mode": "Both",
            "province": "TP. Hồ Chí Minh",
            "teaching_wards": ["Phường Bến Thành"],
            "expected_fee_per_session": 200_000,
            "status": "Approved",
            "availability": "Full",
            "is_default": True,
            "created_at": NOW,
            "updated_at": NOW,
            "subjects": [subjects[0], subjects[4]],
        }
        profile = TutorProfile(**(data | overrides))
        db_session.add(profile)
        db_session.commit()
        return profile

    return create


def seed_application(db_session, profile, request, status, **overrides):
    data = {
        "tutor_id": profile.tutor_id,
        "request_id": request.id,
        "profile_id": profile.id,
        "status": status,
        "introduction": INTRO,
        "created_at": NOW,
        "updated_at": NOW,
    }
    application = TutorApplication(**(data | overrides))
    db_session.add(application)
    db_session.commit()
    return application


def application_body(profile, request, **overrides):
    return {
        "profileId": str(profile.id),
        "requestId": str(request.id),
        "introduction": INTRO,
    } | overrides


async def test_ac_search_01_chi_tim_tin_dang_tuyen_an_thong_tin_rieng(
    client, tutor, requests_factory
):
    _, create_request = requests_factory
    visible = create_request()
    hidden = [
        create_request(status=status) for status in ("PendingReview", "Rejected", "Hired", "Closed")
    ]
    search = await client.get(SEARCH, headers=tutor.headers)
    assert search.status_code == 200, search.text
    assert [item["id"] for item in search.json()["data"]["items"]] == [str(visible.id)]
    response = await client.get(f"/api/tutor-requests/{visible.id}", headers=tutor.headers)
    assert response.status_code == 200
    assert {"address", "studentName", "parent", "parentId", "status"}.isdisjoint(
        response.json()["data"]
    )
    for request in hidden:
        response = await client.get(f"/api/tutor-requests/{request.id}", headers=tutor.headers)
        assert (response.status_code, response.json()["message"]) == (404, "Không tìm thấy tin.")


async def test_ac_search_02_va_05_bo_loc_giao_khoang_phi_va_khu_vuc(
    client, tutor, requests_factory
):
    _, create_request = requests_factory
    a = create_request()
    b = create_request(teaching_mode="Online", min_fee=100_000, max_fee=150_000)
    c = create_request(province="Hà Nội", min_fee=200_000, max_fee=300_000)
    d = create_request(subject_id=6, teaching_mode="Both", min_fee=200_000, max_fee=220_000)
    examples = [
        ({"subjectId": 1, "province": a.province}, [a, b]),
        ({"subjectId": 1, "province": a.province, "teachingMode": "Offline"}, [a]),
        ({"feeFrom": 230_000, "feeTo": 260_000}, [a, c]),
        ({"teachingMode": "Online"}, [b, d]),
        ({"province": a.province, "ward": " p.BÉN  THÀNH "}, [a, d]),
        (
            {
                "subjectId": "",
                "educationLevel": "",
                "teachingMode": "",
                "province": "",
                "ward": "",
                "feeFrom": "",
                "feeTo": "",
                "sort": "",
            },
            [a, b, c, d],
        ),
        ({"educationLevel": "Primary"}, []),
        ({"subjectId": 3}, []),
    ]
    for params, expected in examples:
        result = await client.get(SEARCH, headers=tutor.headers, params=params)
        assert result.status_code == 200, result.text
        data = result.json()["data"]
        assert {item["id"] for item in data["items"]} == {str(row.id) for row in expected}
        assert data["totalCount"] == len(expected)

    for params in (
        {"feeFrom": 300_000, "feeTo": 200_000},
        {"teachingMode": "Both"},
        {"province": "Quận 1"},
        {"ward": "Bến Thành"},
        {"province": "", "ward": "Bến Thành"},
        {"province": a.province, "ward": "a\x00b"},
        {"province": a.province, "ward": "\x00"},
        {"subjectId": 320},
        {"pageSize": 101},
        {"sort": "không hợp lệ"},
    ):
        result = await client.get(SEARCH, headers=tutor.headers, params=params)
        assert result.status_code == 400
        assert result.json()["errors"]


async def test_ac_search_03_xep_hang_truoc_phan_trang_va_diem_thanh_phan(
    client, tutor, requests_factory, profile_factory
):
    _, create_request = requests_factory
    profile = profile_factory(tutor)
    full_match = create_request(ward="  ben thanh")
    partial = create_request(subject_id=6, ward="Phường Sài Gòn", min_fee=100_000, max_fee=180_000)
    online = create_request(subject_id=4, teaching_mode="Online", min_fee=220_000, max_fee=300_000)
    same_subject = create_request(province="Hà Nội", min_fee=300_000, max_fee=400_000)
    result = await client.get(SEARCH, headers=tutor.headers, params={"pageSize": 2, "page": 1})
    assert result.status_code == 200, result.text
    data = result.json()["data"]
    assert (data["totalCount"], data["scoringProfileId"]) == (4, str(profile.id))
    assert [(row["id"], row["matchingScore"]) for row in data["items"]] == [
        (str(full_match.id), 100),
        (str(same_subject.id), 50),
    ]

    result = await client.get(SEARCH, headers=tutor.headers, params={"pageSize": 2, "page": 2})
    assert [(row["id"], row["matchingScore"]) for row in result.json()["data"]["items"]] == [
        (str(online.id), 40),
        (str(partial.id), 25),
    ]
    detail = await client.get(f"/api/tutor-requests/{same_subject.id}", headers=tutor.headers)
    assert detail.json()["data"]["scoringProfileId"] == str(profile.id)
    assert detail.json()["data"]["matchingBreakdown"] == {"subject": 50, "area": 0, "fee": 0}

    for lower, expected in ((250_000, 10), (250_001, 0)):
        boundary = create_request(min_fee=lower, max_fee=300_000)
        detail = await client.get(f"/api/tutor-requests/{boundary.id}", headers=tutor.headers)
        assert detail.json()["data"]["matchingBreakdown"]["fee"] == expected


async def test_d25_tin_cung_diem_xep_theo_lan_duyet_moi_nhat(
    client, tutor, requests_factory, profile_factory
):
    _, create_request = requests_factory
    profile_factory(tutor)
    latest = create_request(reviewed_at=NOW + timedelta(days=1))
    older = create_request(reviewed_at=NOW)

    for page, expected in enumerate((latest, older), start=1):
        result = await client.get(
            SEARCH, headers=tutor.headers, params={"sort": "match", "pageSize": 1, "page": page}
        )
        assert result.status_code == 200, result.text
        data = result.json()["data"]
        assert data["totalCount"] == 2
        assert [(row["id"], row["matchingScore"]) for row in data["items"]] == [
            (str(expected.id), 100)
        ]


async def test_ac_search_04_ho_so_mac_dinh_chua_duyet_khong_tinh_diem(
    client, tutor, profile_factory, requests_factory
):
    _, create_request = requests_factory
    profile_factory(tutor, status="PendingReview")
    profile_factory(tutor, is_default=False)
    older = create_request(reviewed_at=NOW)
    latest = create_request(reviewed_at=NOW + timedelta(days=1))
    result = await client.get(SEARCH, headers=tutor.headers, params={"sort": "match"})
    data = result.json()["data"]
    assert data["scoringProfileId"] is None
    assert [(item["id"], item["matchingScore"]) for item in data["items"]] == [
        (str(latest.id), None),
        (str(older.id), None),
    ]
    detail = await client.get(f"/api/tutor-requests/{older.id}", headers=tutor.headers)
    assert detail.json()["data"]["scoringProfileId"] is None
    assert detail.json()["data"]["matchingBreakdown"] is None


async def test_ac_search_06_07_08_luu_tin_lap_lai_va_pham_vi(
    client, db_session, tutor, other_tutor, requests_factory
):
    parent, create_request = requests_factory
    row = create_request()
    closed = create_request(status="Closed")
    url = f"{SAVED}/{row.id}"
    assert (await client.get(SEARCH, headers=parent.headers)).status_code == 403
    assert (await client.put(url, headers=parent.headers)).status_code == 403
    for invalid in (closed.id, uuid4()):
        result = await client.put(f"{SAVED}/{invalid}", headers=tutor.headers)
        assert (result.status_code, result.json()["message"]) == (404, "Không tìm thấy tin.")
    for _ in range(2):
        result = await client.put(url, headers=tutor.headers)
        assert result.status_code == 200
    saved_rows = list(db_session.scalars(select(SavedTutorRequest)))
    assert len(saved_rows) == 1
    result = await client.get(SAVED, headers=other_tutor.headers)
    assert result.json()["data"]["items"] == []
    result = await client.get(SAVED, headers=tutor.headers)
    assert result.json()["data"]["items"][0]["isAvailable"] is True
    result = await client.get(SEARCH, headers=tutor.headers)
    assert result.json()["data"]["items"][0]["isSaved"] is True
    result = await client.get(SEARCH, headers=other_tutor.headers)
    assert result.json()["data"]["items"][0]["isSaved"] is False

    row.status = "Hired"
    db_session.commit()
    result = await client.get(SAVED, headers=tutor.headers)
    item = result.json()["data"]["items"][0]
    assert item["isAvailable"] is False
    assert {"status", "address", "studentName", "matchingScore"}.isdisjoint(item)
    for _ in range(2):
        assert (await client.delete(url, headers=tutor.headers)).status_code == 200
    assert (await client.get(SAVED, headers=tutor.headers)).json()["data"]["items"] == []


async def test_ac_apply_01_09_ung_tuyen_danh_sach_chi_tiet_va_phan_quyen(
    client, db_session, tutor, other_tutor, profile_factory, requests_factory
):
    parent, create_request = requests_factory
    request = create_request()
    profile = profile_factory(tutor)
    result = await client.post(
        APPLICATIONS,
        headers=tutor.headers,
        json=application_body(profile, request, status="Hired", introduction=f" {INTRO} "),
    )
    assert result.status_code == 201, result.text
    created = result.json()["data"]
    assert created["status"] == "Pending"
    path = f"{APPLICATIONS}/{created['id']}"
    result = await client.get(path, headers=tutor.headers)
    detail = result.json()["data"]
    assert detail["introduction"] == INTRO
    assert detail["profileTitle"] == profile.title
    assert detail["requestAvailable"] is True
    assert {"address", "studentName", "parent"}.isdisjoint(detail["request"])
    result = await client.get(
        f"{APPLICATIONS}/mine", headers=tutor.headers, params={"status": "Pending", "pageSize": 1}
    )
    page = result.json()["data"]
    assert (page["openCount"], page["totalCount"], page["items"][0]["id"]) == (1, 1, created["id"])
    assert page["items"][0]["trialScheduledAtUtc"] is None
    assert page["items"][0]["trialNote"] is None
    assert (await client.get(SEARCH, headers=tutor.headers)).json()["data"]["items"][0][
        "hasOpenApplication"
    ] is True
    assert (await client.get(SEARCH, headers=other_tutor.headers)).json()["data"]["items"][0][
        "hasOpenApplication"
    ] is False
    request.status = "Closed"
    db_session.commit()
    assert (await client.get(path, headers=tutor.headers)).json()["data"][
        "requestAvailable"
    ] is False
    assert (await client.get(path, headers=other_tutor.headers)).status_code == 404
    assert (await client.post(f"{path}/withdraw", headers=other_tutor.headers)).status_code == 404
    assert (
        await client.post(
            APPLICATIONS, headers=parent.headers, json=application_body(profile, request)
        )
    ).status_code == 403
    notice = db_session.scalar(select(Notification).where(Notification.type == "NewApplication"))
    assert notice.recipient_id == parent.user_id
    log = db_session.scalar(select(AuditLog).where(AuditLog.entity_id == UUID(created["id"])))
    assert (log.actor_id, log.from_status, log.to_status) == (tutor.user_id, None, "Pending")


async def test_ac_apply_02_04_07_08_han_muc_trung_va_rut(
    client, db_session, tutor, profile_factory, requests_factory
):
    _, create_request = requests_factory
    profile = profile_factory(tutor)
    target = create_request()
    waiting = [
        seed_application(db_session, profile, create_request(), status)
        for status in ["Pending", "Pending", "Pending", "Viewed", "Viewed"]
    ]
    invited_request = create_request()
    trial_at = NOW + timedelta(days=2)
    trial_note = "Mang đề ôn tập lớp 11."
    invited = seed_application(
        db_session,
        profile,
        invited_request,
        "TrialInvited",
        trial_scheduled_at=trial_at,
        trial_note=trial_note,
    )
    trial_page = (
        await client.get(
            f"{APPLICATIONS}/mine", headers=tutor.headers, params={"status": "TrialInvited"}
        )
    ).json()["data"]
    assert trial_page["items"][0]["trialScheduledAtUtc"] == "2026-11-30T09:00:00Z"
    assert trial_page["items"][0]["trialNote"] == trial_note
    seed_application(db_session, profile, target, "Withdrawn")
    for request, message in ((target, "5 phiếu"), (invited_request, "đã ứng tuyển")):
        result = await client.post(
            APPLICATIONS, headers=tutor.headers, json=application_body(profile, request)
        )
        assert result.status_code == 409
        assert message in result.json()["message"]
    for row in (waiting[0], waiting[-1]):
        result = await client.post(f"{APPLICATIONS}/{row.id}/withdraw", headers=tutor.headers)
        assert (result.status_code, result.json()["data"]["status"]) == (200, "Withdrawn")
        result = await client.post(f"{APPLICATIONS}/{row.id}/withdraw", headers=tutor.headers)
        assert result.status_code == 409
    for row in (
        invited,
        seed_application(db_session, profile, create_request(), "Hired"),
        seed_application(db_session, profile, create_request(), "Rejected"),
    ):
        status = row.status
        result = await client.post(f"{APPLICATIONS}/{row.id}/withdraw", headers=tutor.headers)
        assert result.status_code == 409
        assert result.json()["message"] == "Chỉ rút được phiếu đang chờ xử lý hoặc đã xem."
        db_session.refresh(row)
        assert row.status == status
    assert list(db_session.scalars(select(Notification))) == []
    logs = list(db_session.scalars(select(AuditLog)))
    assert {(log.from_status, log.to_status) for log in logs} == {
        ("Pending", "Withdrawn"),
        ("Viewed", "Withdrawn"),
    }
    data = (await client.get(f"{APPLICATIONS}/mine", headers=tutor.headers)).json()["data"]
    assert data["openCount"] == 3
    result = await client.post(
        APPLICATIONS, headers=tutor.headers, json=application_body(profile, target)
    )
    assert result.status_code == 201


async def test_ac_apply_05_06_kiem_du_lieu_trang_thai_va_nguoi_so_huu(
    client, db_session, tutor, other_tutor, profile_factory, requests_factory
):
    _, create_request = requests_factory
    approved = profile_factory(tutor)
    draft = profile_factory(tutor, status="Draft", is_default=False)
    other = profile_factory(other_tutor)
    live = create_request()
    cases = [
        (approved, live, {"introduction": "a" * 19}, 400),
        (approved, live, {"introduction": "a" * 1001}, 400),
        (approved, live, {"requestId": str(uuid4())}, 404),
        (other, live, {}, 404),
        (draft, live, {}, 409),
        (approved, create_request(status="PendingReview"), {}, 404),
        (approved, create_request(status="Rejected"), {}, 404),
        (approved, create_request(status="Hired"), {}, 409),
        (approved, create_request(status="Closed"), {}, 409),
    ]
    for profile, request, overrides, expected in cases:
        result = await client.post(
            APPLICATIONS,
            headers=tutor.headers,
            json=application_body(profile, request, **overrides),
        )
        assert result.status_code == expected, result.text
    assert list(db_session.scalars(select(TutorApplication))) == []


async def test_ac_apply_03_hai_tin_dong_thoi_chi_tao_duoc_mot_phieu(
    client, db_session, tutor, profile_factory, requests_factory, monkeypatch
):
    engine = db_session.get_bind()
    if engine.dialect.name != "postgresql":
        pytest.skip("Cần PostgreSQL để kiểm khóa dòng.")

    _, create_request = requests_factory
    profile = profile_factory(tutor)
    other_profile = profile_factory(tutor, is_default=False)
    for _ in range(4):
        seed_application(db_session, profile, create_request(), "Pending")
    requests = [application_body(row, create_request()) for row in (profile, other_profile)]

    def request_db():
        with Session(engine, autoflush=False, expire_on_commit=False) as session:
            yield session

    barrier = Barrier(2, timeout=10)
    lock_tutor = TutorProfileRepository.lock_tutor

    def wait_before_lock(repository, tutor_id):
        barrier.wait()
        return lock_tutor(repository, tutor_id)

    monkeypatch.setitem(app.dependency_overrides, get_db, request_db)
    monkeypatch.setattr(TutorProfileRepository, "lock_tutor", wait_before_lock)

    responses = await gather(
        *(client.post(APPLICATIONS, headers=tutor.headers, json=body) for body in requests)
    )

    assert sorted(response.status_code for response in responses) == [201, 409], [
        response.text for response in responses
    ]
    conflict = next(response for response in responses if response.status_code == 409)
    assert "5 phiếu" in conflict.json()["message"]
    applied = next(response for response in responses if response.status_code == 201)
    assert applied.json()["data"]["status"] == "Pending"
    result = await client.get(f"{APPLICATIONS}/mine", headers=tutor.headers)
    assert result.status_code == 200, result.text
    data = result.json()["data"]
    assert data["openCount"] == data["totalCount"] == 5
    assert {item["status"] for item in data["items"]} == {"Pending"}
    assert sum(item["id"] == applied.json()["data"]["id"] for item in data["items"]) == 1
