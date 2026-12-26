from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier
from uuid import UUID

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import as_utc
from app.core.email_sender import LoggingEmailSender
from app.db.models import AuditLog, ClassSession, LearningRoadmap, Notification, RescheduleRequest
from app.repositories.audit_logs import AuditLogRepository
from app.repositories.class_sessions import ClassSessionRepository
from app.repositories.learning_roadmaps import RoadmapRepository
from app.repositories.notifications import NotificationRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.class_sessions import ScheduleSession
from app.services.audit_logs import AuditLogService
from app.services.class_sessions import ClassSessionService
from app.services.errors import ConflictError
from app.services.notifications import NotificationService
from tests.test_learning_roadmaps import create_roadmap
from tests.test_learning_roadmaps import relation as relation
from tests.test_tutor_recruitment import profile_factory as profile_factory
from tests.test_tutor_recruitment import requests_factory as requests_factory

pytestmark = pytest.mark.anyio
NOW = datetime(2026, 12, 9, 10, tzinfo=timezone.utc)
RECORD = {
    "taughtContent": "  Ôn kỹ phương trình bậc hai.  ",
    "homework": " Làm bài tập số 1. ",
    "understandingLevel": 4,
    "tutorNote": " Nắm được cách giải. ",
    "status": "Completed",
    "confirmedAtUtc": "2026-12-01T00:00:00Z",
}


def schedule(start: str, end: str) -> dict[str, str]:
    return {"scheduledStartAtUtc": start, "scheduledEndAtUtc": end}


def proposal(start="2026-12-12T13:00:00Z", end="2026-12-12T14:30:00Z") -> dict[str, str]:
    return {"proposedStartAtUtc": start, "proposedEndAtUtc": end, "reason": " Trùng lịch thi. "}


def session_url(session_id: str) -> str:
    return f"/api/class-sessions/{session_id}"


def request_url(request_id: str) -> str:
    return f"/api/reschedule-requests/{request_id}"


def expect(response, status=200):
    assert response.status_code == status, response.text
    return response.json()["data"]


@pytest.fixture
def clock(monkeypatch):
    time = [NOW]
    monkeypatch.setattr("app.services.class_sessions.utc_now", lambda: time[0])
    return time


@pytest.fixture
async def active(client, relation):
    parent, tutor, add_application = relation
    roadmap = await create_roadmap(client, tutor, add_application())
    url = f"/api/learning-roadmaps/{roadmap['id']}"
    expect(await client.post(f"{url}/submit", headers=tutor.headers))
    expect(await client.post(f"{url}/approve", headers=parent.headers))
    return parent, tutor, url, UUID(roadmap["id"])


async def test_ac_session_01_tu_sinh_va_noi_lich_theo_gio_viet_nam(client, relation, clock):
    parent, tutor, add_application = relation
    roadmap = await create_roadmap(client, tutor, add_application(), endDate="2027-01-12")
    url = f"/api/learning-roadmaps/{roadmap['id']}"
    expect(await client.post(f"{url}/submit", headers=tutor.headers))
    expect(await client.post(f"{url}/approve", headers=parent.headers))
    assert (await client.post(f"{url}/approve", headers=parent.headers)).status_code == 409

    page = expect(await client.get(f"{url}/sessions", headers=tutor.headers))
    assert page["totalCount"] == 8
    assert [item["scheduledStartAtUtc"] for item in page["items"]][-2:] == [
        "2026-12-11T12:00:00Z",
        "2026-12-08T12:00:00Z",
    ]
    assert all(item["status"] == "Scheduled" for item in page["items"])

    schedule_url = f"{url}/sessions/schedule"
    # Buổi bù ở cửa sổ kế tiếp không làm tiêu mất những khung trước nó.
    manual = schedule("2027-01-08T19:15:00+07:00", "2027-01-08T20:00:00+07:00")
    expect(await client.post(schedule_url, headers=tutor.headers, json=manual), 201)
    assert expect(await client.post(f"{url}/sessions/generate", headers=tutor.headers)) == {
        "createdCount": 2
    }
    assert expect(await client.post(f"{url}/sessions/generate", headers=tutor.headers)) == {
        "createdCount": 0
    }
    page = expect(
        await client.get(
            f"{url}/sessions", headers=parent.headers, params={"pageSize": 2, "status": "Scheduled"}
        )
    )
    assert (page["totalCount"], page["page"], page["pageSize"]) == (11, 1, 2)
    filtered = expect(
        await client.get(f"{url}/sessions", headers=parent.headers, params={"status": "Cancelled"})
    )
    assert filtered["totalCount"] == 0
    assert filtered["summary"] == page["summary"]
    assert page["summary"]["scheduled"] == 11
    assert page["summary"]["averageUnderstanding"] is None
    assert page["items"][0]["scheduledStartAtUtc"] == "2027-01-12T12:00:00Z"
    assert page["items"][1]["scheduledStartAtUtc"] == "2027-01-08T12:15:00Z"
    assert not page["items"][0]["canRecord"]
    overlap = await client.post(
        schedule_url,
        headers=tutor.headers,
        json=schedule("2026-12-11T12:15:00Z", "2026-12-11T12:30:00Z"),
    )
    assert (overlap.status_code, overlap.json()["message"]) == (
        409,
        "Khung giờ này trùng với một buổi học khác của lộ trình.",
    )
    contiguous = schedule("2026-12-11T13:30:00Z", "2026-12-11T15:00:00Z")
    expect(await client.post(schedule_url, headers=tutor.headers, json=contiguous), 201)
    beyond_end = schedule("2027-01-12T17:00:00Z", "2027-01-12T18:00:00Z")
    assert (
        await client.post(schedule_url, headers=tutor.headers, json=beyond_end)
    ).status_code == 400


async def test_sinh_lich_muon_van_noi_tiep_cua_so_truoc(client, active, clock):
    _, tutor, url, _ = active
    clock[0] = datetime(2027, 1, 13, 10, tzinfo=timezone.utc)
    response = await client.post(f"{url}/sessions/generate", headers=tutor.headers)
    assert expect(response) == {"createdCount": 8}
    page = expect(await client.get(f"{url}/sessions", headers=tutor.headers))
    by_start = {item["scheduledStartAtUtc"]: item for item in page["items"]}
    assert by_start["2027-01-05T12:00:00Z"]["canRecord"]
    assert "2027-01-29T12:00:00Z" in by_start
    assert "2027-02-02T12:00:00Z" not in by_start


async def test_ac_session_02_04_06_ghi_nhan_xac_nhan_khieu_nai(client, db_session, active, clock):
    parent, tutor, url, roadmap_id = active
    listing = expect(await client.get(f"{url}/sessions", headers=tutor.headers))
    original = listing["items"][-1]
    assert original["canRecord"]
    first = expect(
        await client.post(
            f"{session_url(original['id'])}/record", headers=tutor.headers, json=RECORD
        )
    )
    second = expect(
        await client.post(
            f"{url}/sessions",
            headers=tutor.headers,
            json=RECORD | schedule("2026-12-08T14:00:00Z", "2026-12-08T15:30:00Z"),
        ),
        201,
    )
    for item in (first, second):
        assert item["status"] == "PendingConfirm"
        assert item["confirmedAtUtc"] is None
        assert item["recordedAtUtc"] == NOW.isoformat().replace("+00:00", "Z")
        assert item["understandingLevel"] == 4
        assert item["taughtContent"] == RECORD["taughtContent"].strip()

    first_url, second_url = session_url(first["id"]), session_url(second["id"])
    confirmed = expect(await client.post(f"{first_url}/confirm", headers=parent.headers))
    assert confirmed["status"] == "Completed"
    assert confirmed["confirmedAtUtc"] == first["recordedAtUtc"]
    assert (await client.post(f"{first_url}/confirm", headers=parent.headers)).status_code == 409
    assert (await client.post(f"{first_url}/cancel", headers=tutor.headers)).status_code == 409

    assert (
        await client.post(f"{second_url}/dispute", headers=parent.headers, json={"reason": " "})
    ).status_code == 400
    disputed = expect(
        await client.post(
            f"{second_url}/dispute", headers=parent.headers, json={"reason": " Buổi học ngắn hơn. "}
        )
    )
    assert disputed["disputeReason"] == "Buổi học ngắn hơn."
    expect(await client.post(f"{second_url}/confirm", headers=parent.headers))

    third = expect(
        await client.post(
            f"{url}/sessions",
            headers=tutor.headers,
            json=RECORD | schedule("2026-12-08T16:00:00Z", "2026-12-08T17:30:00Z"),
        ),
        201,
    )
    third_url = session_url(third["id"])
    expect(
        await client.post(f"{third_url}/dispute", headers=parent.headers, json={"reason": "Sai."})
    )
    expect(await client.post(f"{third_url}/cancel", headers=tutor.headers))

    view = expect(await client.get(f"{url}/sessions", headers=parent.headers))
    updated = {item["id"]: item for item in view["items"]}
    assert updated[second["id"]]["disputeReason"] is None
    assert updated[third["id"]]["status"] == "Cancelled"
    logs = list(
        db_session.scalars(
            select(AuditLog).where(
                AuditLog.entity == "ClassSession",
                AuditLog.entity_id.in_([UUID(item["id"]) for item in (first, second, third)]),
            )
        )
    )
    assert {(log.action, log.to_status) for log in logs} == {
        ("Generate", "Scheduled"),
        ("Record", "PendingConfirm"),
        ("RecordDirect", "PendingConfirm"),
        ("Confirm", "Completed"),
        ("Dispute", "Disputed"),
        ("Cancel", "Cancelled"),
    }
    notices = list(db_session.scalars(select(Notification).where(Notification.type == "Session")))
    assert len(notices) == 8
    assert {n.link for n in notices if n.recipient_id == tutor.user_id} == {
        f"/tutor/roadmaps/{roadmap_id}?tab=sessions"
    }
    assert {n.link for n in notices if n.recipient_id == parent.user_id} == {
        f"/parent/roadmaps/{roadmap_id}?tab=sessions"
    }


async def test_ac_session_03_sai_du_lieu_va_lo_trinh_chua_active(client, active, relation, clock):
    _, tutor, url, _ = active
    original = expect(await client.get(f"{url}/sessions", headers=tutor.headers))["items"][-2]
    future_url = f"{session_url(original['id'])}/record"
    response = await client.post(future_url, headers=tutor.headers, json=RECORD)
    assert (response.status_code, response.json()["message"]) == (
        409,
        "Buổi học chưa kết thúc, chưa thể ghi nhận.",
    )
    valid = RECORD | schedule("2026-12-08T14:00:00Z", "2026-12-08T15:00:00Z")
    invalid = (
        (schedule("2026-12-09T14:00:00Z", "2026-12-09T15:00:00Z"), "scheduledEndAtUtc"),
        ({"scheduledEndAtUtc": valid["scheduledStartAtUtc"]}, "scheduledEndAtUtc"),
        ({"scheduledStartAtUtc": "2026-12-08T14:00:00"}, "scheduledStartAtUtc"),
        ({"scheduledStartAtUtc": "1796738400"}, "scheduledStartAtUtc"),
        ({"understandingLevel": 6}, "understandingLevel"),
        ({"understandingLevel": True}, "understandingLevel"),
        ({"taughtContent": "  aaaa  "}, "taughtContent"),
        ({"homework": 42}, "homework"),
        ({"tutorNote": "\x00"}, "tutorNote"),
    )
    for changes, field in invalid:
        response = await client.post(f"{url}/sessions", headers=tutor.headers, json=valid | changes)
        assert response.status_code == 400, response.text
        assert any(field in error for error in response.json()["errors"])

    draft = await create_roadmap(client, tutor, relation[2]())
    response = await client.post(
        f"/api/learning-roadmaps/{draft['id']}/sessions", headers=tutor.headers, json=valid
    )
    assert (response.status_code, response.json()["message"]) == (
        409,
        "Chỉ thao tác buổi học cho lộ trình đang học.",
    )
    assert expect(await client.get(f"{url}/sessions", headers=tutor.headers))["totalCount"] == 8


async def test_ac_session_07_chap_nhan_doi_lich_va_xoa_nhac(client, db_session, active, clock):
    parent, tutor, url, roadmap_id = active
    scheduled = expect(await client.get(f"{url}/sessions", headers=tutor.headers))["items"][-2]
    session_id = UUID(scheduled["id"])
    row = db_session.get(ClassSession, session_id)
    row.reminder_sent_at = NOW
    db_session.commit()

    propose_url = f"{session_url(scheduled['id'])}/reschedule-requests"
    outcome = expect(await client.post(propose_url, headers=tutor.headers, json=proposal()), 201)
    assert outcome["request"]["reason"] == "Trùng lịch thi."
    assert not outcome["request"]["canRespond"]
    request_id = outcome["request"]["id"]
    for viewer, count, can_respond in ((tutor, 1, False), (parent, 0, True)):
        page = expect(await client.get(f"{url}/sessions", headers=viewer.headers))
        item = next(item for item in page["items"] if item["id"] == scheduled["id"])
        assert item["myRescheduleCount"] == count
        assert item["rescheduleRequests"][0]["canRespond"] is can_respond

    proposed = proposal()
    response = await client.post(f"{request_url(request_id)}/accept", headers=parent.headers)
    assert expect(response) == {
        "id": request_id,
        "status": "Accepted",
        "sessionStatus": "Scheduled",
        "scheduledStartAtUtc": proposed["proposedStartAtUtc"],
        "scheduledEndAtUtc": proposed["proposedEndAtUtc"],
    }
    assert db_session.get(ClassSession, session_id).reminder_sent_at is None
    assert (
        await client.post(f"{request_url(request_id)}/reject", headers=parent.headers)
    ).status_code == 409
    assert db_session.get(RescheduleRequest, UUID(request_id)).responded_at is not None
    events = list(
        db_session.scalars(select(AuditLog).where(AuditLog.entity_id == UUID(request_id)))
    )
    assert {(e.action, e.from_status, e.to_status) for e in events} == {
        ("Propose", None, "Pending"),
        ("Accept", "Pending", "Accepted"),
    }
    notices = list(db_session.scalars(select(Notification).where(Notification.type == "Session")))
    assert {(n.recipient_id, n.link) for n in notices} == {
        (parent.user_id, f"/parent/roadmaps/{roadmap_id}?tab=sessions"),
        (tutor.user_id, f"/tutor/roadmaps/{roadmap_id}?tab=sessions"),
    }


async def test_ac_session_08_moi_ben_mot_luot_va_moc_hai_gio(client, db_session, active, clock):
    parent, tutor, url, _ = active
    item = expect(await client.get(f"{url}/sessions", headers=tutor.headers))["items"][-2]
    propose_url = f"{session_url(item['id'])}/reschedule-requests"
    proposed = proposal()
    clock[0] = datetime(2026, 12, 11, 10, 1, tzinfo=timezone.utc)
    near = await client.post(propose_url, headers=parent.headers, json=proposed)
    assert (near.status_code, near.json()["message"]) == (
        409,
        "Chỉ đề nghị đổi lịch trước giờ học ít nhất 2 giờ.",
    )

    clock[0] = datetime(2026, 12, 11, 10, tzinfo=timezone.utc)
    first = expect(await client.post(propose_url, headers=tutor.headers, json=proposed), 201)
    first_url = request_url(first["request"]["id"])
    pending = await client.post(propose_url, headers=parent.headers, json=proposed)
    assert (pending.status_code, pending.json()["message"]) == (
        409,
        "Buổi học đang có đề nghị đổi lịch chờ phản hồi.",
    )
    assert (await client.post(f"{first_url}/accept", headers=tutor.headers)).status_code == 403
    rejected = expect(await client.post(f"{first_url}/reject", headers=parent.headers))
    assert rejected == {
        "id": first["request"]["id"],
        "status": "Rejected",
        "sessionStatus": "Scheduled",
    }
    session = db_session.get(ClassSession, UUID(item["id"]))
    assert as_utc(session.scheduled_start_at) == datetime(2026, 12, 11, 12, tzinfo=timezone.utc)
    second = expect(await client.post(propose_url, headers=parent.headers, json=proposed), 201)
    second_url = request_url(second["request"]["id"])
    expect(await client.post(f"{second_url}/reject", headers=tutor.headers))
    cancelled = expect(await client.post(propose_url, headers=tutor.headers, json=proposed))
    assert cancelled == {
        "outcome": "SessionCancelled",
        "sessionStatus": "Cancelled",
        "request": None,
    }
    assert len(list(db_session.scalars(select(RescheduleRequest)))) == 2
    assert db_session.get(ClassSession, UUID(item["id"])).status == "Cancelled"
    replacement = schedule(item["scheduledStartAtUtc"], item["scheduledEndAtUtc"])
    expect(
        await client.post(f"{url}/sessions/schedule", headers=tutor.headers, json=replacement), 201
    )


async def test_doi_lich_kiem_tra_lai_trung_gio_va_thoi_diem(client, active, clock):
    parent, tutor, url, _ = active
    item = expect(await client.get(f"{url}/sessions", headers=tutor.headers))["items"][-2]
    propose_url = f"{session_url(item['id'])}/reschedule-requests"
    already_scheduled = proposal("2026-12-15T12:15:00Z", "2026-12-15T13:00:00Z")
    response = await client.post(propose_url, headers=tutor.headers, json=already_scheduled)
    assert response.status_code == 409
    outcome = expect(await client.post(propose_url, headers=tutor.headers, json=proposal()), 201)
    accept_url = f"{request_url(outcome['request']['id'])}/accept"
    expect(
        await client.post(
            f"{url}/sessions/schedule",
            headers=tutor.headers,
            json=schedule("2026-12-12T13:00:00Z", "2026-12-12T14:30:00Z"),
        ),
        201,
    )
    overlap = await client.post(accept_url, headers=parent.headers)
    assert (overlap.status_code, overlap.json()["message"]) == (
        409,
        "Khung giờ đề xuất trùng với một buổi học khác của lộ trình.",
    )
    clock[0] = datetime(2026, 12, 12, 13, tzinfo=timezone.utc)
    expired = await client.post(accept_url, headers=parent.headers)
    assert expired.status_code == 409
    assert "tương lai" in expired.json()["message"]


async def test_ac_session_10_vai_tro_va_ngoai_pham_vi(client, active, clock, make_account):
    parent, tutor, url, _ = active
    other_tutor, other_parent, admin = make_account(2), make_account(3), make_account(1)
    item = expect(await client.get(f"{url}/sessions", headers=tutor.headers))["items"][-2]
    base = session_url(item["id"])
    proposed = expect(
        await client.post(f"{base}/reschedule-requests", headers=tutor.headers, json=proposal()),
        201,
    )
    request = request_url(proposed["request"]["id"])
    checks = [
        ("get", f"{url}/sessions", other_tutor, None, 404),
        ("get", f"{url}/sessions", admin, None, 403),
        ("post", f"{base}/record", other_tutor, RECORD, 404),
        ("post", f"{base}/cancel", other_tutor, None, 404),
        ("post", f"{base}/confirm", other_parent, None, 404),
        ("post", f"{base}/dispute", other_parent, {"reason": "Sai."}, 404),
        ("post", f"{request}/reject", other_parent, None, 404),
        ("post", f"{base}/confirm", tutor, None, 403),
        ("post", f"{url}/sessions/generate", parent, None, 403),
        (
            "post",
            f"{url}/sessions",
            parent,
            RECORD | schedule("2026-12-08T14:00:00Z", "2026-12-08T15:30:00Z"),
            403,
        ),
    ]
    for method, target, account, body, status in checks:
        response = await client.request(method, target, headers=account.headers, json=body)
        assert response.status_code == status, response.text


async def test_xac_nhan_buoi_da_day_sau_khi_ket_thuc_lo_trinh(client, db_session, active, clock):
    parent, tutor, url, roadmap_id = active
    item = expect(await client.get(f"{url}/sessions", headers=tutor.headers))["items"][-1]
    base = session_url(item["id"])
    expect(await client.post(f"{base}/record", headers=tutor.headers, json=RECORD))
    db_session.get(LearningRoadmap, roadmap_id).status = "Ended"
    db_session.commit()
    assert (
        expect(await client.post(f"{base}/confirm", headers=parent.headers))["status"]
        == "Completed"
    )


async def test_hai_yeu_cau_len_lich_trung_gio_cung_luc(client, db_session, active, clock):
    bind = db_session.get_bind()
    if bind.dialect.name != "postgresql":
        pytest.skip("Dùng PostgreSQL để kiểm tra khóa dòng.")
    _, tutor, _, roadmap_id = active
    identity = expect(await client.get("/api/auth/me", headers=tutor.headers))
    user = CurrentUserResponse.model_validate(identity)
    body = ScheduleSession.model_validate(schedule("2026-12-12T13:00:00Z", "2026-12-12T14:30:00Z"))
    start = Barrier(2, timeout=10)

    def create():
        with Session(bind, autoflush=False, expire_on_commit=False) as db:
            service = ClassSessionService(
                RoadmapRepository(db),
                ClassSessionRepository(db),
                AuditLogService(AuditLogRepository(db)),
                NotificationService(NotificationRepository(db), LoggingEmailSender()),
            )
            start.wait()
            try:
                return service.schedule(roadmap_id, user, body).status
            except ConflictError as error:
                assert str(error) == "Khung giờ này trùng với một buổi học khác của lộ trình."
                return "Conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: create(), range(2), timeout=20))
    assert sorted(results) == ["Conflict", "Scheduled"]
