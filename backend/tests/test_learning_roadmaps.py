from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.email_sender import LoggingEmailSender
from app.db.models import AuditLog, ClassSession, LearningRoadmap, Notification
from app.repositories.audit_logs import AuditLogRepository
from app.repositories.class_sessions import ClassSessionRepository
from app.repositories.learning_roadmaps import RoadmapRepository
from app.repositories.notifications import NotificationRepository
from app.repositories.tutor_applications import TutorApplicationRepository
from app.schemas.learning_roadmaps import CreateRoadmapRequest
from app.services.audit_logs import AuditLogService
from app.services.errors import ConflictError
from app.services.learning_roadmaps import RoadmapService
from app.services.notifications import NotificationService
from tests.test_tutor_recruitment import profile_factory as profile_factory
from tests.test_tutor_recruitment import requests_factory as requests_factory
from tests.test_tutor_recruitment import seed_application

pytestmark = pytest.mark.anyio
ROADMAPS = "/api/learning-roadmaps"
APPLICATIONS = "/api/tutor-applications"
NOW = datetime(2026, 12, 4, 17, tzinfo=timezone.utc)


def content(**overrides):
    return {
        "goal": "Đạt 8 điểm Toán cuối học kỳ 1.",
        "scheduleSlots": [
            {"dayOfWeek": 2, "startTime": "19:00", "endTime": "20:30"},
            {"dayOfWeek": 5, "startTime": "19:00", "endTime": "20:30"},
        ],
        "scheduleNote": "Mang theo đề Toán lớp 11.",
        "feePerSession": 200_000,
        "startDate": "2026-12-08",
        "planItems": [
            {
                "weekNumber": week,
                "plannedContent": f"Ôn tập Toán lớp 11, tuần {week}.",
                "plannedSessions": 2,
            }
            for week in range(1, 5)
        ],
    } | overrides


@pytest.fixture
def relation(db_session, tutor, profile_factory, requests_factory, monkeypatch):
    monkeypatch.setattr("app.services.learning_roadmaps.utc_now", lambda: NOW)
    parent, create_request = requests_factory
    profile = profile_factory(tutor)

    def add_application(status="Hired"):
        request = create_request(status="Hired" if status == "Hired" else "Recruiting")
        return seed_application(db_session, profile, request, status)

    return parent, tutor, add_application


async def create_roadmap(client, tutor, application, **overrides):
    response = await client.post(
        ROADMAPS,
        headers=tutor.headers,
        json=content(applicationId=str(application.id), **overrides),
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


async def test_ac_roadmap_01_tao_nhap_va_tra_lien_ket(client, db_session, relation):
    parent, tutor, add_application = relation
    application = add_application()
    unused_application = add_application()
    created = await create_roadmap(
        client, tutor, application, status="Active", parentId=str(uuid4()), subjectId=999
    )
    assert created["status"] == "Draft"
    roadmap = db_session.get(LearningRoadmap, UUID(created["id"]))
    assert (roadmap.tutor_id, roadmap.parent_id, roadmap.student_id, roadmap.subject_id) == (
        tutor.user_id,
        parent.user_id,
        application.request.student_id,
        1,
    )
    url = f"{ROADMAPS}/{roadmap.id}"
    detail = await client.get(url, headers=tutor.headers)
    assert detail.status_code == 200, detail.text
    data = detail.json()["data"]
    assert len(data["planItems"]) == 4
    assert [item["weekNumber"] for item in data["planItems"]] == [1, 2, 3, 4]
    assert data["relation"]["address"] == "Địa chỉ riêng của phụ huynh"
    assert data["relation"]["counterpart"]["phone"] == "0987654321"
    assert data["relation"]["studentGradeLevel"] == 11
    assert data["relation"]["studentName"] is None
    tutor_list = await client.get(f"{ROADMAPS}/mine", headers=tutor.headers)
    assert tutor_list.json()["data"]["items"][0]["studentName"] is None
    assert data["relation"]["subjectName"] == "Toán"
    parent_view = await client.get(url, headers=parent.headers)
    parent_relation = parent_view.json()["data"]["relation"]
    assert parent_relation["counterpart"]["phone"] == "0912345678"
    assert parent_relation["studentName"] == application.request.student.full_name
    assert "email" not in data["relation"]["counterpart"]
    applications = await client.get(f"{APPLICATIONS}/mine", headers=tutor.headers)
    returned = {item["id"]: item["roadmapId"] for item in applications.json()["data"]["items"]}
    assert returned == {str(application.id): str(roadmap.id), str(unused_application.id): None}
    listed = await client.get(
        f"{ROADMAPS}/mine", headers=parent.headers, params={"status": "Draft", "pageSize": 1}
    )
    page = listed.json()["data"]
    assert page["totalCount"] == 1
    assert page["items"][0]["id"] == str(roadmap.id)
    assert "phone" not in page["items"][0]["counterpart"]


async def test_ac_roadmap_02_chi_phieu_hired_cua_minh_va_chong_trung(
    client, db_session, relation, make_account
):
    _, tutor, add_application = relation
    trial = add_application("TrialInvited")
    hired = add_application()
    await create_roadmap(client, tutor, hired)
    other_tutor = make_account(2)
    checks = [
        (tutor, trial, 409, "Chỉ tạo lộ trình cho phiếu đã nhận dạy chính thức."),
        (tutor, hired, 409, "Phiếu này đã có lộ trình."),
        (other_tutor, hired, 404, "Không tìm thấy phiếu ứng tuyển."),
    ]
    for user, application, status, message in checks:
        response = await client.post(
            ROADMAPS,
            headers=user.headers,
            json=content(applicationId=str(application.id)),
        )
        assert (response.status_code, response.json()["message"]) == (status, message)
    assert len(list(db_session.scalars(select(LearningRoadmap)))) == 1


async def test_ac_roadmap_03_04_gui_duyet_sua_lai_va_dong_y(
    client, db_session, relation, monkeypatch
):
    parent, tutor, add_application = relation
    created = await create_roadmap(client, tutor, add_application())
    roadmap_id = created["id"]
    url = f"{ROADMAPS}/{roadmap_id}"
    submitted = await client.post(f"{url}/submit", headers=tutor.headers)
    assert submitted.json()["data"]["status"] == "PendingParent"
    locked = await client.put(url, headers=tutor.headers, json=content())
    assert (locked.status_code, locked.json()["message"]) == (
        409,
        "Chỉ sửa được lộ trình ở trạng thái Nháp.",
    )
    missing = await client.post(f"{url}/request-changes", headers=parent.headers, json={})
    assert missing.status_code == 400
    feedback = "Xin đổi lịch sang thứ Bảy."
    changes = await client.post(
        f"{url}/request-changes", headers=parent.headers, json={"feedback": feedback}
    )
    assert changes.json()["data"]["status"] == "Draft"
    detail = await client.get(url, headers=tutor.headers)
    assert detail.json()["data"]["parentFeedback"] == feedback
    revised = content(
        scheduleSlots=[{"dayOfWeek": 6, "startTime": "19:00", "endTime": "20:30"}],
        planItems=[{"weekNumber": 1, "plannedContent": "Ôn Toán học kỳ I.", "plannedSessions": 1}],
    )
    updated = await client.put(url, headers=tutor.headers, json=revised)
    assert updated.status_code == 200, updated.text
    detail = (await client.get(url, headers=tutor.headers)).json()["data"]
    assert detail["scheduleSlots"] == revised["scheduleSlots"]
    assert [item["plannedContent"] for item in detail["planItems"]] == ["Ôn Toán học kỳ I."]
    assert detail["submittedAtUtc"] == "2026-12-04T17:00:00Z"
    resubmitted_at = NOW.replace(hour=18)
    monkeypatch.setattr("app.services.learning_roadmaps.utc_now", lambda: resubmitted_at)
    submitted_again = await client.post(f"{url}/submit", headers=tutor.headers)
    assert submitted_again.json()["data"]["status"] == "PendingParent"
    monkeypatch.setattr("app.services.learning_roadmaps.utc_now", lambda: NOW.replace(hour=19))
    approved = await client.post(f"{url}/approve", headers=parent.headers)
    assert approved.json()["data"]["status"] == "Active"
    repeated = await client.post(f"{url}/approve", headers=parent.headers)
    assert repeated.status_code == 409
    detail = (await client.get(url, headers=parent.headers)).json()["data"]
    assert detail["parentFeedback"] is None
    assert detail["submittedAtUtc"] == "2026-12-04T18:00:00Z"
    assert detail["approvedAtUtc"] == "2026-12-04T19:00:00Z"
    assert (await client.put(url, headers=tutor.headers, json=revised)).status_code == 409
    notices = list(db_session.scalars(select(Notification).where(Notification.type == "Roadmap")))
    assert sorted((str(row.recipient_id), row.link) for row in notices) == sorted(
        [(str(parent.user_id), f"/parent/roadmaps/{roadmap_id}")] * 2
        + [(str(tutor.user_id), f"/tutor/roadmaps/{roadmap_id}")] * 2
    )
    logs = list(db_session.scalars(select(AuditLog).where(AuditLog.entity == "LearningRoadmap")))
    assert sorted(row.action for row in logs) == [
        "Approve",
        "Create",
        "RequestChanges",
        "Submit",
        "Submit",
    ]
    for row in logs:
        assert (row.from_status, row.to_status) == {
            "Create": (None, "Draft"),
            "Submit": ("Draft", "PendingParent"),
            "RequestChanges": ("PendingParent", "Draft"),
            "Approve": ("PendingParent", "Active"),
        }[row.action]


async def test_ac_roadmap_05_phan_quyen_tin_va_lop(client, relation, make_account):
    parent, tutor, add_application = relation
    roadmap = await create_roadmap(client, tutor, add_application())
    url = f"{ROADMAPS}/{roadmap['id']}"
    submitted = await client.post(f"{url}/submit", headers=tutor.headers)
    assert submitted.status_code == 200, submitted.text
    other_tutor, other_parent, admin = (make_account(role) for role in (2, 3, 1))
    assert (await client.get(url, headers=other_tutor.headers)).status_code == 404
    assert (await client.get(url, headers=other_parent.headers)).status_code == 404
    outsider_approval = await client.post(f"{url}/approve", headers=other_parent.headers)
    assert (outsider_approval.status_code, outsider_approval.json()["message"]) == (
        404,
        "Không tìm thấy lộ trình.",
    )
    assert (await client.post(f"{url}/approve", headers=tutor.headers)).status_code == 403
    assert (await client.put(url, headers=parent.headers, json=content())).status_code == 403
    assert (await client.get(url, headers=admin.headers)).status_code == 403
    only_own = await client.get(f"{ROADMAPS}/mine", headers=other_parent.headers)
    assert only_own.json()["data"]["items"] == []
    still_pending = await client.get(url, headers=parent.headers)
    assert still_pending.json()["data"]["status"] == "PendingParent"


async def test_ac_roadmap_06_kiem_du_lieu_tung_truong(client, db_session, relation):
    _, tutor, add_application = relation
    application = add_application()
    overlap = [
        {"dayOfWeek": 1, "startTime": "19:00", "endTime": "20:30"},
        {"dayOfWeek": 1, "startTime": "20:00", "endTime": "21:00"},
    ]
    plan_item = {"weekNumber": 1, "plannedContent": "Ôn tập.", "plannedSessions": 2}
    cases = [
        ({"goal": "ngắn"}, "goal"),
        ({"scheduleSlots": []}, "scheduleSlots"),
        (
            {"scheduleSlots": [{"dayOfWeek": 1, "startTime": "20:00", "endTime": "19:00"}]},
            "endTime",
        ),
        ({"scheduleSlots": overlap}, "scheduleSlots"),
        ({"feePerSession": 150_500}, "feePerSession"),
        ({"endDate": "2026-12-07"}, "endDate"),
        ({"planItems": []}, "planItems"),
        ({"planItems": [plan_item, plan_item]}, "weekNumber"),
        ({"planItems": [plan_item | {"plannedSessions": 8}]}, "plannedSessions"),
        ({"startDate": 1796688000}, "startDate"),
    ]
    for invalid, field in cases:
        response = await client.post(
            ROADMAPS,
            headers=tutor.headers,
            json=content(applicationId=str(application.id), **invalid),
        )
        assert response.status_code == 400, response.text
        assert any(field in error for error in response.json()["errors"]), response.text
    assert db_session.scalar(select(LearningRoadmap)) is None


async def test_ac_roadmap_07_hoan_thanh_idempotent(client, db_session, relation):
    parent, tutor, add_application = relation
    active = await create_roadmap(client, tutor, add_application())
    draft = await create_roadmap(client, tutor, add_application())
    active_url, draft_url = (f"{ROADMAPS}/{row['id']}" for row in (active, draft))
    await client.post(f"{active_url}/submit", headers=tutor.headers)
    await client.post(f"{active_url}/approve", headers=parent.headers)
    active_detail = await client.get(active_url, headers=tutor.headers)
    draft_detail = await client.get(draft_url, headers=tutor.headers)
    active_item = active_detail.json()["data"]["planItems"][0]["id"]
    draft_item = draft_detail.json()["data"]["planItems"][0]["id"]
    url = f"{active_url}/plan-items/{active_item}/completion"
    audit_before = len(list(db_session.scalars(select(AuditLog))))
    for value in (True, True, False):
        result = await client.put(url, headers=tutor.headers, json={"isDone": value})
        assert result.status_code == 200, result.text
        assert result.json()["data"]["isDone"] is value
    assert len(list(db_session.scalars(select(AuditLog)))) == audit_before
    assert (await client.put(url, headers=parent.headers, json={"isDone": True})).status_code == 403
    assert (
        await client.put(url, headers=tutor.headers, json={"isDone": "true"})
    ).status_code == 400
    wrong_item = await client.put(
        f"{active_url}/plan-items/{draft_item}/completion",
        headers=tutor.headers,
        json={"isDone": True},
    )
    assert (wrong_item.status_code, wrong_item.json()["message"]) == (
        404,
        "Không tìm thấy mục kế hoạch.",
    )
    conflict = await client.put(
        f"{draft_url}/plan-items/{draft_item}/completion",
        headers=tutor.headers,
        json={"isDone": True},
    )
    assert (conflict.status_code, conflict.json()["message"]) == (
        409,
        "Chỉ đánh dấu được kế hoạch của lộ trình đang học.",
    )


async def test_ac_roadmap_08_tinh_ngay_gui_theo_gio_viet_nam(client, relation):
    _, tutor, add_application = relation
    roadmap = await create_roadmap(client, tutor, add_application(), startDate="2026-12-04")
    url = f"{ROADMAPS}/{roadmap['id']}"
    rejected = await client.post(f"{url}/submit", headers=tutor.headers)
    assert rejected.status_code == 400, rejected.text
    assert any("startDate" in error for error in rejected.json()["errors"])
    still_draft = await client.get(url, headers=tutor.headers)
    assert still_draft.json()["data"]["status"] == "Draft"
    updated = await client.put(url, headers=tutor.headers, json=content(startDate="2026-12-05"))
    assert updated.status_code == 200, updated.text
    submitted = await client.post(f"{url}/submit", headers=tutor.headers)
    assert submitted.json()["data"]["status"] == "PendingParent"


async def test_tao_hai_lo_trinh_dong_thoi_chi_luu_mot(db_session, relation):
    bind = db_session.get_bind()
    if bind.dialect.name != "postgresql":
        pytest.skip("Dùng PostgreSQL để kiểm tra khóa dòng.")
    _, tutor, add_application = relation
    application_id = add_application().id
    body = CreateRoadmapRequest.model_validate(content(applicationId=str(application_id)))
    start = Barrier(2, timeout=10)

    def create():
        with Session(bind, autoflush=False, expire_on_commit=False) as session:
            service = RoadmapService(
                RoadmapRepository(session),
                TutorApplicationRepository(session),
                AuditLogService(AuditLogRepository(session)),
                NotificationService(NotificationRepository(session), LoggingEmailSender()),
                ClassSessionRepository(session),
            )
            start.wait()
            try:
                return service.create(tutor.user_id, body).status
            except ConflictError as error:
                assert str(error) == "Phiếu này đã có lộ trình."
                return "Conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(create) for _ in range(2)]
        assert sorted(future.result(timeout=15) for future in futures) == ["Conflict", "Draft"]
    assert len(list(db_session.scalars(select(LearningRoadmap)))) == 1


@pytest.mark.parametrize("action", ["approve", "request-changes"])
async def test_d34_khong_duyet_khi_chua_gui_hoac_da_dong_y(client, relation, action):
    parent, tutor, add_application = relation
    roadmap = await create_roadmap(client, tutor, add_application())
    url = f"{ROADMAPS}/{roadmap['id']}"
    payload = {"feedback": "Xin đổi lịch học."} if action == "request-changes" else None

    for state in ("Draft", "Active"):
        if state == "Active":
            assert (await client.post(f"{url}/submit", headers=tutor.headers)).status_code == 200
            assert (await client.post(f"{url}/approve", headers=parent.headers)).status_code == 200
        response = await client.post(f"{url}/{action}", headers=parent.headers, json=payload)
        assert response.status_code == 409
        detail = await client.get(url, headers=parent.headers)
        assert detail.status_code == 200
        assert detail.json()["data"]["status"] == state
        assert detail.json()["data"]["parentFeedback"] is None


async def test_ac_roadmap_09_ket_thuc_lo_trinh(
    client, db_session, make_account, relation, monkeypatch
):
    parent, tutor, add_application = relation
    monkeypatch.setattr(
        "app.services.assessments.utc_now",
        lambda: datetime(2026, 12, 9, 10, tzinfo=timezone.utc),
    )
    admin = make_account(1)
    other_tutor = make_account(2)
    other_parent = make_account(3)

    roadmap = await create_roadmap(client, tutor, add_application())
    roadmap_id = UUID(roadmap["id"])
    url = f"{ROADMAPS}/{roadmap_id}"

    # Draft và PendingParent không được phép kết thúc.
    draft_end = await client.post(f"{url}/end", headers=tutor.headers)
    assert draft_end.status_code == 409
    assert draft_end.json()["message"] == "Chỉ kết thúc được lộ trình đang học."

    assert (await client.post(f"{url}/submit", headers=tutor.headers)).status_code == 200
    pending_end = await client.post(f"{url}/end", headers=parent.headers)
    assert pending_end.status_code == 409
    assert pending_end.json()["message"] == "Chỉ kết thúc được lộ trình đang học."

    assert (await client.post(f"{url}/approve", headers=parent.headers)).status_code == 200
    detail_before = (await client.get(url, headers=tutor.headers)).json()["data"]
    assert detail_before["endedAtUtc"] is None
    plan_item_id = detail_before["planItems"][0]["id"]

    # Seed thêm buổi PendingConfirm và Disputed để kiểm tra chúng không bị hủy nhầm.
    extra_sessions = [
        ClassSession(
            roadmap_id=roadmap_id,
            scheduled_start_at=datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc),
            scheduled_end_at=datetime(2026, 12, 1, 13, 30, tzinfo=timezone.utc),
            status="PendingConfirm",
            taught_content="Ôn tập chương hàm số.",
            understanding_level=4,
            recorded_at=NOW,
            created_at=NOW,
            updated_at=NOW,
        ),
        ClassSession(
            roadmap_id=roadmap_id,
            scheduled_start_at=datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc),
            scheduled_end_at=datetime(2026, 12, 2, 13, 30, tzinfo=timezone.utc),
            status="PendingConfirm",
            taught_content="Luyện tập hình không gian.",
            understanding_level=3,
            recorded_at=NOW,
            created_at=NOW,
            updated_at=NOW,
        ),
        ClassSession(
            roadmap_id=roadmap_id,
            scheduled_start_at=datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc),
            scheduled_end_at=datetime(2026, 12, 3, 13, 30, tzinfo=timezone.utc),
            status="Disputed",
            taught_content="Kiểm tra giữa chương.",
            understanding_level=2,
            recorded_at=NOW,
            dispute_reason="Chưa đủ thời lượng buổi học.",
            created_at=NOW,
            updated_at=NOW,
        ),
    ]
    db_session.add_all(extra_sessions)
    db_session.commit()
    confirm_target_id, dispute_target_id, disputed_id = [s.id for s in extra_sessions]

    created_assessment = await client.post(
        f"{url}/assessments",
        headers=tutor.headers,
        json={
            "title": "Kiểm tra giữa kỳ",
            "testDate": "2026-12-08",
            "score": 8.0,
            "targetScore": 9.0,
        },
    )
    assert created_assessment.status_code == 201, created_assessment.text
    assessment_id = created_assessment.json()["data"]["id"]

    # Phân quyền trước khi kết thúc.
    assert (await client.post(f"{url}/end")).status_code == 401
    assert (await client.post(f"{url}/end", headers=admin.headers)).status_code == 403
    for outsider in (other_tutor, other_parent):
        not_found = await client.post(f"{url}/end", headers=outsider.headers)
        assert not_found.status_code == 404
        assert not_found.json()["message"] == "Không tìm thấy lộ trình."
    missing_res = await client.post(f"{ROADMAPS}/{uuid4()}/end", headers=parent.headers)
    assert missing_res.status_code == 404

    scheduled_ids = list(
        db_session.scalars(
            select(ClassSession.id).where(
                ClassSession.roadmap_id == roadmap_id, ClassSession.status == "Scheduled"
            )
        )
    )
    assert scheduled_ids

    # Phụ huynh kết thúc lộ trình.
    ended = await client.post(f"{url}/end", headers=parent.headers)
    assert ended.status_code == 200, ended.text
    assert ended.json()["data"] == {
        "id": str(roadmap_id),
        "status": "Ended",
        "endedAtUtc": "2026-12-04T17:00:00Z",
    }
    detail_after = await client.get(url, headers=tutor.headers)
    assert detail_after.status_code == 200
    assert detail_after.json()["data"]["status"] == "Ended"
    assert detail_after.json()["data"]["endedAtUtc"] == "2026-12-04T17:00:00Z"

    # Toàn bộ Scheduled chuyển Cancelled; PendingConfirm và Disputed giữ nguyên.
    db_session.expire_all()
    for session_id in scheduled_ids:
        row = db_session.get(ClassSession, session_id)
        assert row is not None and row.status == "Cancelled"
    assert db_session.get(ClassSession, confirm_target_id).status == "PendingConfirm"
    assert db_session.get(ClassSession, dispute_target_id).status == "PendingConfirm"
    assert db_session.get(ClassSession, disputed_id).status == "Disputed"

    # Audit log cho lộ trình và các buổi bị tự động hủy + thông báo cho gia sư.
    end_logs = list(
        db_session.scalars(
            select(AuditLog).where(
                AuditLog.entity == "LearningRoadmap",
                AuditLog.entity_id == roadmap_id,
                AuditLog.action == "End",
            )
        )
    )
    assert len(end_logs) == 1
    assert (end_logs[0].from_status, end_logs[0].to_status) == ("Active", "Ended")

    cancelled_logs = list(
        db_session.scalars(
            select(AuditLog).where(
                AuditLog.entity == "ClassSession",
                AuditLog.action == "CancelAfterRoadmapEnd",
                AuditLog.entity_id.in_(scheduled_ids),
            )
        )
    )
    assert len(cancelled_logs) == len(scheduled_ids)
    assert all(
        (log.from_status, log.to_status) == ("Scheduled", "Cancelled")
        for log in cancelled_logs
    )

    tutor_notifs = list(
        db_session.scalars(
            select(Notification).where(
                Notification.recipient_id == tutor.user_id,
                Notification.link == f"/tutor/roadmaps/{roadmap_id}",
            )
        )
    )
    assert any("kết thúc" in item.message.lower() for item in tutor_notifs)

    # Phụ huynh vẫn xác nhận hoặc khiếu nại được buổi PendingConfirm sau khi Ended.
    confirm_after = await client.post(
        f"/api/class-sessions/{confirm_target_id}/confirm", headers=parent.headers
    )
    assert confirm_after.status_code == 200
    assert confirm_after.json()["data"]["status"] == "Completed"

    dispute_after = await client.post(
        f"/api/class-sessions/{dispute_target_id}/dispute",
        headers=parent.headers,
        json={"reason": "Cần đối soát lại buổi học."},
    )
    assert dispute_after.status_code == 200
    assert dispute_after.json()["data"]["status"] == "Disputed"

    # Lộ trình Ended không cho phép ghi thêm hoặc kết thúc lần 2.
    assert (await client.post(f"{url}/end", headers=tutor.headers)).status_code == 409
    assert (await client.put(url, headers=tutor.headers, json=content())).status_code == 409
    assert (
        await client.put(
            f"{url}/plan-items/{plan_item_id}/completion",
            headers=tutor.headers,
            json={"isDone": True},
        )
    ).status_code == 409
    assert (
        await client.post(f"{url}/sessions/generate", headers=tutor.headers)
    ).status_code == 409
    assert (
        await client.post(
            f"{url}/sessions/schedule",
            headers=tutor.headers,
            json={
                "scheduledStartAtUtc": "2026-12-10T12:00:00Z",
                "scheduledEndAtUtc": "2026-12-10T13:30:00Z",
            },
        )
    ).status_code == 409
    assert (
        await client.post(
            f"{url}/sessions",
            headers=tutor.headers,
            json={
                "scheduledStartAtUtc": "2026-12-01T10:00:00Z",
                "scheduledEndAtUtc": "2026-12-01T11:30:00Z",
                "taughtContent": "Nội dung ghi bổ sung.",
                "understandingLevel": 4,
            },
        )
    ).status_code == 409
    assert (
        await client.post(
            f"{url}/assessments",
            headers=tutor.headers,
            json={"title": "Kiểm tra sau kết thúc", "testDate": "2026-12-08", "score": 9.0},
        )
    ).status_code == 409
    assert (
        await client.put(
            f"/api/assessments/{assessment_id}",
            headers=tutor.headers,
            json={"title": "Sửa điểm sau kết thúc", "testDate": "2026-12-08", "score": 9.0},
        )
    ).status_code == 409
    assert (
        await client.post(
            f"{url}/progress-reports",
            headers=tutor.headers,
            json={"periodStart": "2026-12-01", "periodEnd": "2026-12-07"},
        )
    ).status_code == 409

    # Gia sư cũng có thể kết thúc một lộ trình Active khác và phụ huynh nhận thông báo.
    second = await create_roadmap(client, tutor, add_application())
    second_id = UUID(second["id"])
    assert (
        await client.post(f"{ROADMAPS}/{second_id}/submit", headers=tutor.headers)
    ).status_code == 200
    assert (
        await client.post(f"{ROADMAPS}/{second_id}/approve", headers=parent.headers)
    ).status_code == 200
    tutor_ended = await client.post(f"{ROADMAPS}/{second_id}/end", headers=tutor.headers)
    assert tutor_ended.status_code == 200
    assert tutor_ended.json()["data"]["status"] == "Ended"
    parent_notifs = list(
        db_session.scalars(
            select(Notification).where(
                Notification.recipient_id == parent.user_id,
                Notification.link == f"/parent/roadmaps/{second_id}",
            )
        )
    )
    assert any("kết thúc" in item.message.lower() for item in parent_notifs)


async def test_ac_roadmap_09_ket_thuc_dong_thoi_chi_mot_lenh_thanh_cong(
    client, db_session, relation
):
    bind = db_session.get_bind()
    if bind.dialect.name != "postgresql":
        pytest.skip("Cần PostgreSQL để kiểm tra kết thúc lộ trình đồng thời.")

    parent, tutor, add_application = relation
    roadmap = await create_roadmap(client, tutor, add_application())
    roadmap_id = UUID(roadmap["id"])
    url = f"{ROADMAPS}/{roadmap_id}"
    assert (await client.post(f"{url}/submit", headers=tutor.headers)).status_code == 200
    assert (await client.post(f"{url}/approve", headers=parent.headers)).status_code == 200

    barrier = Barrier(2, timeout=10)

    def run_end(actor_id: UUID, *, is_tutor: bool) -> str:
        with Session(bind, autoflush=False, expire_on_commit=False) as session:
            service = RoadmapService(
                RoadmapRepository(session),
                TutorApplicationRepository(session),
                AuditLogService(AuditLogRepository(session)),
                NotificationService(NotificationRepository(session), LoggingEmailSender()),
                ClassSessionRepository(session),
            )
            barrier.wait()
            try:
                return service.end(actor_id, roadmap_id, is_tutor=is_tutor).status
            except ConflictError as error:
                assert str(error) == "Chỉ kết thúc được lộ trình đang học."
                return "Conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = [
            pool.submit(run_end, parent.user_id, is_tutor=False),
            pool.submit(run_end, tutor.user_id, is_tutor=True),
        ]
        assert sorted(future.result(timeout=15) for future in outcomes) == ["Conflict", "Ended"]

    end_logs = list(
        db_session.scalars(
            select(AuditLog).where(
                AuditLog.entity == "LearningRoadmap",
                AuditLog.entity_id == roadmap_id,
                AuditLog.action == "End",
            )
        )
    )
    assert len(end_logs) == 1


@pytest.mark.parametrize(
    ("role_id", "path"),
    [
        (1, "/api/tutor-profiles"),
        (1, "/api/tutor-requests"),
        (1, "/api/student-verifications"),
        (1, "/api/violation-reports"),
        (3, "/api/conversations/mine"),
        (3, "/api/notifications"),
        (3, "/api/tutor-requests/mine"),
        (3, "/api/violation-reports/mine"),
    ],
)
async def test_gioi_han_so_trang_khong_vuot_int32(client, make_account, role_id, path):
    account = make_account(role_id)
    response = await client.get(path, headers=account.headers, params={"page": 2_147_483_648})
    assert response.status_code == 400
