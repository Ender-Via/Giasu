from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.email_sender import LoggingEmailSender
from app.db.models import Assessment, LearningRoadmap
from app.repositories.assessments import AssessmentRepository
from app.repositories.audit_logs import AuditLogRepository
from app.repositories.class_sessions import ClassSessionRepository
from app.repositories.learning_roadmaps import RoadmapRepository
from app.repositories.notifications import NotificationRepository
from app.repositories.tutor_applications import TutorApplicationRepository
from app.schemas.assessments import AssessmentWriteRequest
from app.services.assessments import AssessmentService
from app.services.audit_logs import AuditLogService
from app.services.errors import ConflictError
from app.services.learning_roadmaps import RoadmapService
from app.services.notifications import NotificationService
from tests.test_tutor_recruitment import profile_factory as profile_factory
from tests.test_tutor_recruitment import requests_factory as requests_factory
from tests.test_tutor_recruitment import seed_application

pytestmark = pytest.mark.anyio
ROADMAPS = "/api/learning-roadmaps"
ASSESSMENTS = "/api/assessments"
NOW = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)


def assessment_payload(**overrides):
    return {
        "title": "Kiểm tra 45 phút Đại số",
        "testDate": "2026-12-04",
        "score": 7.75,
        "targetScore": 8.5,
        "note": "Làm tốt phần phương trình bậc nhất.",
    } | overrides


@pytest.fixture
def learning_setup(db_session, tutor, profile_factory, requests_factory, monkeypatch):
    monkeypatch.setattr("app.services.assessments.utc_now", lambda: NOW)
    parent, create_request = requests_factory
    profile = profile_factory(tutor)

    def create_roadmap_row(
        *,
        status: str = "Active",
        start_date: date = date(2026, 12, 1),
    ) -> LearningRoadmap:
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
            start_date=start_date,
            end_date=None,
            status=status,
            parent_feedback=None,
            submitted_at=NOW,
            approved_at=NOW if status in ("Active", "Ended") else None,
            created_at=NOW,
            updated_at=NOW,
        )
        db_session.add(roadmap)
        db_session.commit()
        return roadmap

    return parent, tutor, create_roadmap_row


async def test_ac_progress_01_nhap_va_sua_diem_bai_kiem_tra(client, db_session, learning_setup):
    _, tutor, create_roadmap_row = learning_setup
    roadmap = create_roadmap_row(status="Active", start_date=date(2026, 12, 1))
    url = f"{ROADMAPS}/{roadmap.id}/assessments"

    empty = await client.get(url, headers=tutor.headers)
    assert empty.status_code == 200, empty.text
    assert empty.json()["data"] == {
        "items": [],
        "summary": {
            "count": 0,
            "averageScore": None,
            "latestScore": None,
            "latestTargetScore": None,
        },
    }

    created = await client.post(url, headers=tutor.headers, json=assessment_payload())
    assert created.status_code == 201, created.text
    created_data = created.json()["data"]
    assert created_data["roadmapId"] == str(roadmap.id)
    assert created_data["title"] == "Kiểm tra 45 phút Đại số"
    assert created_data["testDate"] == "2026-12-04"
    assert created_data["score"] == 7.75
    assert created_data["targetScore"] == 8.5

    updated = await client.put(
        f"{ASSESSMENTS}/{created_data['id']}",
        headers=tutor.headers,
        json=assessment_payload(score=8.25, note="Đã sửa bài tập về nhà."),
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["data"]["score"] == 8.25
    assert updated.json()["data"]["note"] == "Đã sửa bài tập về nhà."

    listed = await client.get(url, headers=tutor.headers)
    assert listed.status_code == 200, listed.text
    body = listed.json()["data"]
    assert len(body["items"]) == 1
    assert body["items"][0]["score"] == 8.25
    assert body["summary"] == {
        "count": 1,
        "averageScore": 8.25,
        "latestScore": 8.25,
        "latestTargetScore": 8.5,
    }
    saved = db_session.get(Assessment, UUID(created_data["id"]))
    assert saved is not None
    assert float(saved.score) == 8.25


async def test_ac_progress_02_du_lieu_va_trang_thai_lo_trinh_khong_hop_le(
    client, db_session, learning_setup
):
    _, tutor, create_roadmap_row = learning_setup
    active = create_roadmap_row(status="Active", start_date=date(2026, 12, 1))
    pending = create_roadmap_row(status="PendingParent", start_date=date(2026, 12, 1))
    draft = create_roadmap_row(status="Draft", start_date=date(2026, 12, 1))
    ended = create_roadmap_row(status="Ended", start_date=date(2026, 12, 1))
    active_url = f"{ROADMAPS}/{active.id}/assessments"

    invalid_cases = [
        {"score": -0.1},
        {"score": 10.1},
        {"score": 8.125},
        {"score": "8.00000000000000000000000000001"},
        {"score": True},
        {"targetScore": -0.01},
        {"targetScore": 10.01},
        {"targetScore": 7.123},
        {"targetScore": "8.00000000000000000000000000001"},
        {"testDate": "2026-12-06"},
        {"testDate": "2026-11-30"},
        {"testDate": "04/12/2026"},
        {"title": "A"},
        {"title": "   "},
        {"title": "T" * 151},
        {"note": "G" * 501},
    ]
    for overrides in invalid_cases:
        response = await client.post(
            active_url, headers=tutor.headers, json=assessment_payload(**overrides)
        )
        assert response.status_code == 400, f"{overrides}: {response.text}"
        assert response.json()["errors"], response.text

    assert db_session.scalar(select(Assessment)) is None

    for non_active in (pending, draft, ended):
        conflict = await client.post(
            f"{ROADMAPS}/{non_active.id}/assessments",
            headers=tutor.headers,
            json=assessment_payload(),
        )
        assert conflict.status_code == 409, conflict.text
        assert conflict.json()["message"] == "Chỉ nhập điểm kiểm tra cho lộ trình đang học."

    created = await client.post(active_url, headers=tutor.headers, json=assessment_payload())
    assert created.status_code == 201
    assessment_id = created.json()["data"]["id"]

    for overrides in (
        {"score": 8.125},
        {"score": "8.00000000000000000000000000001"},
        {"targetScore": "8.00000000000000000000000000001"},
        {"testDate": "2026-12-06"},
        {"testDate": "2026-11-30"},
    ):
        bad_put = await client.put(
            f"{ASSESSMENTS}/{assessment_id}",
            headers=tutor.headers,
            json=assessment_payload(**overrides),
        )
        assert bad_put.status_code == 400, bad_put.text

    active.status = "Ended"
    db_session.commit()
    put_conflict = await client.put(
        f"{ASSESSMENTS}/{assessment_id}",
        headers=tutor.headers,
        json=assessment_payload(score=9),
    )
    assert put_conflict.status_code == 409
    assert put_conflict.json()["message"] == "Chỉ nhập điểm kiểm tra cho lộ trình đang học."


async def test_ac_progress_03_xem_danh_sach_va_phan_quyen(
    client, db_session, learning_setup, make_account, monkeypatch
):
    parent, tutor, create_roadmap_row = learning_setup
    other_tutor = make_account(2)
    other_parent = make_account(3)
    admin = make_account(1)
    roadmap = create_roadmap_row(status="Active", start_date=date(2026, 12, 1))
    url = f"{ROADMAPS}/{roadmap.id}/assessments"

    t1 = datetime(2026, 12, 5, 8, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 5, 9, 0, tzinfo=timezone.utc)
    monkeypatch.setattr("app.services.assessments.utc_now", lambda: t2)
    second = await client.post(
        url,
        headers=tutor.headers,
        json=assessment_payload(title="Kiểm tra lần 2", testDate="2026-12-05", score=9.0),
    )
    assert second.status_code == 201

    monkeypatch.setattr("app.services.assessments.utc_now", lambda: t1)
    first = await client.post(
        url,
        headers=tutor.headers,
        json=assessment_payload(
            title="Kiểm tra lần 1", testDate="2026-12-01", score=7.0, targetScore=None, note=None
        ),
    )
    assert first.status_code == 201
    first_id = first.json()["data"]["id"]

    parent_list = await client.get(url, headers=parent.headers)
    assert parent_list.status_code == 200, parent_list.text
    data = parent_list.json()["data"]
    assert [item["title"] for item in data["items"]] == ["Kiểm tra lần 1", "Kiểm tra lần 2"]
    assert data["summary"] == {
        "count": 2,
        "averageScore": 8.0,
        "latestScore": 9.0,
        "latestTargetScore": 8.5,
    }

    assert (
        await client.post(url, headers=parent.headers, json=assessment_payload())
    ).status_code == 403
    assert (
        await client.put(
            f"{ASSESSMENTS}/{first_id}", headers=parent.headers, json=assessment_payload()
        )
    ).status_code == 403

    assert (await client.get(url, headers=admin.headers)).status_code == 403
    assert (
        await client.post(url, headers=admin.headers, json=assessment_payload())
    ).status_code == 403
    assert (
        await client.put(
            f"{ASSESSMENTS}/{first_id}", headers=admin.headers, json=assessment_payload()
        )
    ).status_code == 403

    for outsider in (other_tutor, other_parent):
        not_found_get = await client.get(url, headers=outsider.headers)
        assert not_found_get.status_code == 404
        assert not_found_get.json()["message"] == "Không tìm thấy lộ trình."

    other_post = await client.post(url, headers=other_tutor.headers, json=assessment_payload())
    assert other_post.status_code == 404
    assert other_post.json()["message"] == "Không tìm thấy lộ trình."

    other_put = await client.put(
        f"{ASSESSMENTS}/{first_id}", headers=other_tutor.headers, json=assessment_payload()
    )
    assert other_put.status_code == 404
    assert other_put.json()["message"] == "Không tìm thấy bài kiểm tra."

    missing_get = await client.get(f"{ROADMAPS}/{uuid4()}/assessments", headers=tutor.headers)
    assert missing_get.status_code == 404
    assert missing_get.json()["message"] == "Không tìm thấy lộ trình."

    assert (await client.get(url)).status_code == 401
    assert (await client.post(url, json=assessment_payload())).status_code == 401


async def test_bien_diem_va_ranh_gioi_gio_viet_nam(client, learning_setup, monkeypatch):
    _, tutor, create_roadmap_row = learning_setup
    roadmap = create_roadmap_row(status="Active", start_date=date(2026, 12, 1))
    url = f"{ROADMAPS}/{roadmap.id}/assessments"

    # 16:30 UTC ngày 05/12 là 23:30 giờ Việt Nam (vẫn ngày 05/12)
    monkeypatch.setattr(
        "app.services.assessments.utc_now",
        lambda: datetime(2026, 12, 5, 16, 30, tzinfo=timezone.utc),
    )
    still_dec5 = await client.post(
        url,
        headers=tutor.headers,
        json=assessment_payload(testDate="2026-12-06"),
    )
    assert still_dec5.status_code == 400

    # 17:30 UTC ngày 05/12 là 00:30 ngày 06/12 giờ Việt Nam -> 2026-12-06 hợp lệ
    monkeypatch.setattr(
        "app.services.assessments.utc_now",
        lambda: datetime(2026, 12, 5, 17, 30, tzinfo=timezone.utc),
    )
    r1 = await client.post(
        url,
        headers=tutor.headers,
        json=assessment_payload(
            title="Bài kiểm tra 0 điểm",
            testDate="2026-12-01",
            score=0,
            targetScore=None,
            note="   ",
        ),
    )
    r2 = await client.post(
        url,
        headers=tutor.headers,
        json=assessment_payload(
            title="Bài kiểm tra 10 điểm",
            testDate="2026-12-06",
            score=10,
            targetScore=10,
            note=None,
        ),
    )
    assert r1.status_code == 201, r1.text
    assert r2.status_code == 201, r2.text
    assert r1.json()["data"]["note"] is None
    assert r1.json()["data"]["targetScore"] is None

    listed = await client.get(url, headers=tutor.headers)
    assert listed.status_code == 200
    assert listed.json()["data"]["summary"] == {
        "count": 2,
        "averageScore": 5.0,
        "latestScore": 10.0,
        "latestTargetScore": 10.0,
    }


async def test_sua_hai_session_ghi_du_truong_khong_tron_cot(
    client, db_session, learning_setup
):
    _, tutor, create_roadmap_row = learning_setup
    roadmap = create_roadmap_row(status="Active", start_date=date(2026, 12, 1))
    created = await client.post(
        f"{ROADMAPS}/{roadmap.id}/assessments",
        headers=tutor.headers,
        json=assessment_payload(score=7.75, note="Ghi chú cũ"),
    )
    assert created.status_code == 201
    assessment_id = UUID(created.json()["data"]["id"])

    bind = db_session.get_bind()
    with (
        Session(bind, autoflush=False, expire_on_commit=False) as session_a,
        Session(bind, autoflush=False, expire_on_commit=False) as session_b,
    ):
        # Giả lập B đã đọc bản ghi cũ trước khi A cập nhật điểm 8.25.
        assert session_b.get(Assessment, assessment_id) is not None
        res_a = AssessmentService(AssessmentRepository(session_a)).update_assessment(
            tutor.user_id,
            assessment_id,
            AssessmentWriteRequest.model_validate(
                assessment_payload(score=8.25, note="Ghi chú cũ")
            ),
        )
        res_b = AssessmentService(AssessmentRepository(session_b)).update_assessment(
            tutor.user_id,
            assessment_id,
            AssessmentWriteRequest.model_validate(
                assessment_payload(score=7.75, note="Ghi chú mới")
            ),
        )

    assert (res_a.score, res_a.note) == (8.25, "Ghi chú cũ")
    assert (res_b.score, res_b.note) == (7.75, "Ghi chú mới")
    db_session.expire_all()
    saved = db_session.get(Assessment, assessment_id)
    assert saved is not None
    assert (float(saved.score), saved.note) == (res_b.score, res_b.note)


async def test_hai_lenh_sua_dong_thoi_giu_nhat_quan_phan_hoi_va_db(
    client, db_session, learning_setup
):
    bind = db_session.get_bind()
    if bind.dialect.name != "postgresql":
        pytest.skip("Cần PostgreSQL để kiểm tra hai lệnh PUT đồng thời.")
    _, tutor, create_roadmap_row = learning_setup
    roadmap = create_roadmap_row(status="Active", start_date=date(2026, 12, 1))
    created = await client.post(
        f"{ROADMAPS}/{roadmap.id}/assessments",
        headers=tutor.headers,
        json=assessment_payload(score=7.75, note="Ghi chú cũ"),
    )
    assert created.status_code == 201
    assessment_id = UUID(created.json()["data"]["id"])

    barrier = Barrier(2, timeout=10)
    payloads = [
        AssessmentWriteRequest.model_validate(assessment_payload(score=8.25, note="Ghi chú cũ")),
        AssessmentWriteRequest.model_validate(assessment_payload(score=7.75, note="Ghi chú mới")),
    ]

    def run_update(body: AssessmentWriteRequest) -> tuple[float, str | None]:
        with Session(bind, autoflush=False, expire_on_commit=False) as session:
            service = AssessmentService(AssessmentRepository(session))
            barrier.wait()
            result = service.update_assessment(tutor.user_id, assessment_id, body)
            return result.score, result.note

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run_update, body) for body in payloads]
        returned = {future.result(timeout=15) for future in futures}

    assert returned == {(8.25, "Ghi chú cũ"), (7.75, "Ghi chú mới")}
    db_session.expire_all()
    saved = db_session.get(Assessment, assessment_id)
    assert saved is not None
    assert (float(saved.score), saved.note) in returned


async def test_ket_thuc_lo_trinh_dong_thoi_voi_nhap_va_sua_diem_postgresql(
    client, db_session, learning_setup
):
    bind = db_session.get_bind()
    if bind.dialect.name != "postgresql":
        pytest.skip("Cần PostgreSQL để kiểm tra khóa lộ trình đồng thời với nhập điểm.")

    parent, tutor, create_roadmap_row = learning_setup
    roadmap = create_roadmap_row(status="Active", start_date=date(2026, 12, 1))
    created = await client.post(
        f"{ROADMAPS}/{roadmap.id}/assessments",
        headers=tutor.headers,
        json=assessment_payload(score=7.5),
    )
    assert created.status_code == 201
    existing_id = UUID(created.json()["data"]["id"])

    barrier = Barrier(2, timeout=10)

    def end_roadmap() -> str:
        with Session(bind, autoflush=False, expire_on_commit=False) as session:
            service = RoadmapService(
                RoadmapRepository(session),
                TutorApplicationRepository(session),
                AuditLogService(AuditLogRepository(session)),
                NotificationService(NotificationRepository(session), LoggingEmailSender()),
                ClassSessionRepository(session),
            )
            barrier.wait()
            return service.end(parent.user_id, roadmap.id, is_tutor=False).status

    def create_or_conflict() -> str:
        body = AssessmentWriteRequest.model_validate(
            assessment_payload(title="Bài đua khóa", score=9.0)
        )
        with Session(bind, autoflush=False, expire_on_commit=False) as session:
            service = AssessmentService(AssessmentRepository(session))
            barrier.wait()
            try:
                service.create_assessment(tutor.user_id, roadmap.id, body)
                return "Created"
            except ConflictError:
                return "Conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        f_end = pool.submit(end_roadmap)
        f_create = pool.submit(create_or_conflict)
        assert f_end.result(timeout=15) == "Ended"
        create_outcome = f_create.result(timeout=15)

    assert create_outcome in {"Created", "Conflict"}
    db_session.expire_all()
    saved_assessments = list(
        db_session.scalars(select(Assessment).where(Assessment.roadmap_id == roadmap.id))
    )
    assert len(saved_assessments) == (2 if create_outcome == "Created" else 1)

    roadmap_two = create_roadmap_row(status="Active", start_date=date(2026, 12, 1))
    created_two = await client.post(
        f"{ROADMAPS}/{roadmap_two.id}/assessments",
        headers=tutor.headers,
        json=assessment_payload(score=6.5),
    )
    assert created_two.status_code == 201
    target_id = UUID(created_two.json()["data"]["id"])
    assert target_id != existing_id

    barrier_two = Barrier(2, timeout=10)

    def end_second() -> str:
        with Session(bind, autoflush=False, expire_on_commit=False) as session:
            service = RoadmapService(
                RoadmapRepository(session),
                TutorApplicationRepository(session),
                AuditLogService(AuditLogRepository(session)),
                NotificationService(NotificationRepository(session), LoggingEmailSender()),
                ClassSessionRepository(session),
            )
            barrier_two.wait()
            return service.end(parent.user_id, roadmap_two.id, is_tutor=False).status

    def update_or_conflict() -> str:
        body = AssessmentWriteRequest.model_validate(
            assessment_payload(title="Cập nhật đua khóa", score=8.75)
        )
        with Session(bind, autoflush=False, expire_on_commit=False) as session:
            service = AssessmentService(AssessmentRepository(session))
            barrier_two.wait()
            try:
                service.update_assessment(tutor.user_id, target_id, body)
                return "Updated"
            except ConflictError:
                return "Conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        f_end2 = pool.submit(end_second)
        f_update = pool.submit(update_or_conflict)
        assert f_end2.result(timeout=15) == "Ended"
        update_outcome = f_update.result(timeout=15)

    assert update_outcome in {"Updated", "Conflict"}
    db_session.expire_all()
    refreshed = db_session.get(Assessment, target_id)
    assert refreshed is not None
    assert float(refreshed.score) == (8.75 if update_outcome == "Updated" else 6.5)
