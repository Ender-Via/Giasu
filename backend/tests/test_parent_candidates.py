from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.email_sender import LoggingEmailSender
from app.db.models import AuditLog, Notification, Tutor, TutorApplication, TutorProfileEvidence
from app.repositories.audit_logs import AuditLogRepository
from app.repositories.notifications import NotificationRepository
from app.repositories.parent_candidates import ParentCandidateRepository
from app.repositories.recruitment import RecruitmentRepository
from app.services.audit_logs import AuditLogService
from app.services.errors import ConflictError
from app.services.notifications import NotificationService
from app.services.parent_candidates import ParentCandidateService
from tests.test_tutor_recruitment import (
    APPLICATIONS,
    NOW,
    SAVED,
    SEARCH,
    seed_application,
)
from tests.test_tutor_recruitment import profile_factory as profile_factory
from tests.test_tutor_recruitment import requests_factory as requests_factory

pytestmark = pytest.mark.anyio


@pytest.fixture
def recruitment(db_session, make_account, profile_factory, requests_factory):
    parent, create_request = requests_factory
    request = create_request()

    def candidate(status, **overrides):
        tutor = make_account(2)
        profile = profile_factory(tutor)
        application = seed_application(db_session, profile, request, status, **overrides)
        return tutor, application

    return parent, request, candidate


async def test_ac_apply_10_11_xem_ung_vien_va_gioi_han_thong_tin(client, db_session, recruitment):
    parent, request, candidate = recruitment
    applicant, pending = candidate("Pending")
    _, trial = candidate("TrialInvited", created_at=NOW + timedelta(hours=1))
    _, withdrawn = candidate("Withdrawn", created_at=NOW - timedelta(hours=1))
    db_session.get(Tutor, applicant.user_id).verification_status = "Verified"
    db_session.add(
        TutorProfileEvidence(
            profile_id=pending.profile_id,
            file_ref="private/degree.pdf",
            file_name="degree.pdf",
            content_type="application/pdf",
            size_bytes=50,
            created_at=NOW,
        )
    )
    db_session.commit()
    path = f"/api/tutor-requests/{request.id}/applications"
    response = await client.get(path, headers=parent.headers)
    assert response.status_code == 200, response.text
    assert "degree.pdf" not in response.text
    items = response.json()["data"]["items"]
    assert [item["id"] for item in items] == [str(row.id) for row in (pending, trial, withdrawn)]
    assert items[0]["tutor"]["verificationStatus"] == "Verified"
    assert items[0]["profile"]["subjectNames"] == ["Toán", "Vật lý"]
    assert items[0]["profile"]["evidenceCount"] == 1
    assert all({"phone", "email"}.isdisjoint(item["tutor"]) for item in items)
    page = await client.get(path, headers=parent.headers, params={"page": 2, "pageSize": 1})
    assert page.json()["data"]["items"][0]["id"] == str(trial.id)
    assert page.json()["data"]["totalCount"] == 3
    filtered = await client.get(path, headers=parent.headers, params={"status": "Withdrawn"})
    assert filtered.json()["data"]["totalCount"] == 1

    for application, expected in [
        (pending, "Viewed"),
        (pending, "Viewed"),
        (withdrawn, "Withdrawn"),
    ]:
        detail = await client.get(f"{APPLICATIONS}/{application.id}", headers=parent.headers)
        assert detail.status_code == 200, detail.text
        assert "degree.pdf" not in detail.text
        data = detail.json()["data"]
        assert data["status"] == expected
        assert {"phone", "email"}.isdisjoint(data["tutor"])
        assert data["profile"]["description"] == "Dạy Toán và Vật lý ở bậc THPT."
    logs = list(db_session.scalars(select(AuditLog)))
    assert [(log.entity_id, log.from_status, log.to_status) for log in logs] == [
        (pending.id, "Pending", "Viewed")
    ]
    assert db_session.scalar(select(Notification)) is None


async def test_loc_nhom_ung_vien_truoc_phan_trang(client, recruitment, make_account):
    parent, request, candidate = recruitment
    for status in ("Pending", "Viewed", "TrialInvited", "Rejected", "Withdrawn"):
        candidate(status)
    path = f"/api/tutor-requests/{request.id}/applications"
    first = await client.get(
        path, headers=parent.headers, params={"group": "waiting", "pageSize": 1}
    )
    second = await client.get(
        path, headers=parent.headers, params={"group": "waiting", "pageSize": 1, "page": 2}
    )
    assert first.status_code == second.status_code == 200
    assert first.json()["data"]["totalCount"] == second.json()["data"]["totalCount"] == 2
    assert {
        first.json()["data"]["items"][0]["status"],
        second.json()["data"]["items"][0]["status"],
    } == {"Pending", "Viewed"}
    for group, expected in (("trial", {"TrialInvited"}), ("closed", {"Rejected", "Withdrawn"})):
        response = await client.get(path, headers=parent.headers, params={"group": group})
        assert response.status_code == 200
        assert {item["status"] for item in response.json()["data"]["items"]} == expected
        assert response.json()["data"]["totalCount"] == len(expected)
    combined = await client.get(
        path, headers=parent.headers, params={"group": "waiting", "status": "Viewed"}
    )
    assert combined.json()["data"]["totalCount"] == 1
    assert combined.json()["data"]["items"][0]["status"] == "Viewed"
    invalid = await client.get(path, headers=parent.headers, params={"group": "invalid"})
    assert invalid.status_code == 400
    outsider = make_account(3)
    outside = await client.get(path, headers=outsider.headers, params={"group": "waiting"})
    assert outside.status_code == 404


async def test_ac_apply_12_tu_choi_ung_vien(client, db_session, recruitment):
    parent, _, candidate = recruitment
    tutor, viewed = candidate("Viewed")
    _, pending = candidate("Pending")
    _, trial = candidate("TrialInvited")
    url = f"{APPLICATIONS}/{viewed.id}/reject"
    invalid = await client.post(url, headers=parent.headers, json={"reason": "x" * 501})
    assert invalid.status_code == 400, invalid.text
    assert viewed.status == "Viewed"
    reason = "Lịch dạy không phù hợp."
    rejected = await client.post(url, headers=parent.headers, json={"reason": f" {reason} "})
    assert rejected.json()["data"]["status"] == "Rejected"
    no_reason = await client.post(f"{APPLICATIONS}/{pending.id}/reject", headers=parent.headers)
    assert no_reason.json()["data"]["status"] == "Rejected"
    conflict = await client.post(f"{APPLICATIONS}/{trial.id}/reject", headers=parent.headers)
    assert (conflict.status_code, conflict.json()["message"]) == (
        409,
        "Chỉ từ chối được phiếu đang chờ xử lý hoặc đã xem.",
    )
    detail = await client.get(f"{APPLICATIONS}/{viewed.id}", headers=tutor.headers)
    assert detail.json()["data"]["decisionReason"] == reason
    assert pending.decision_reason is None
    notices = list(db_session.scalars(select(Notification)))
    assert {notice.recipient_id for notice in notices} == {viewed.tutor_id, pending.tutor_id}
    assert {notice.type for notice in notices} == {"ApplicationStatus"}


async def test_ac_apply_13_14_moi_day_thu_va_khong_nhan(
    client, db_session, recruitment, monkeypatch
):
    monkeypatch.setattr("app.services.parent_candidates.utc_now", lambda: NOW)
    parent, request, candidate = recruitment
    tutor, viewed = candidate("Viewed")
    _, another = candidate("Viewed")
    url = f"{APPLICATIONS}/{viewed.id}"
    for invalid in (NOW, NOW + timedelta(days=31), NOW.replace(tzinfo=None)):
        response = await client.post(
            f"{url}/invite-trial",
            headers=parent.headers,
            json={"trialScheduledAtUtc": invalid.isoformat()},
        )
        assert response.status_code == 400, response.text
        assert viewed.status == "Viewed"

    scheduled = NOW + timedelta(days=30)
    note = "Buổi thử tại nhà, mang theo đề lớp 11."
    invited = await client.post(
        f"{url}/invite-trial",
        headers=parent.headers,
        json={"trialScheduledAtUtc": scheduled.isoformat(), "trialNote": note},
    )
    assert invited.status_code == 200, invited.text
    assert invited.json()["data"]["status"] == "TrialInvited"
    detail = (await client.get(url, headers=tutor.headers)).json()["data"]
    assert datetime.fromisoformat(detail["trialScheduledAtUtc"]) == scheduled
    assert detail["trialNote"] == note
    assert (await client.post(f"{url}/withdraw", headers=tutor.headers)).status_code == 409

    reason = "Cách giảng chưa phù hợp với học sinh."
    declined = await client.post(f"{url}/not-hire", headers=parent.headers, json={"reason": reason})
    assert declined.json()["data"]["status"] == "NotHired"
    assert viewed.decision_reason == reason
    assert request.status == "Recruiting"
    for action in ("not-hire", "hire"):
        conflict = await client.post(
            f"{APPLICATIONS}/{another.id}/{action}", headers=parent.headers
        )
        assert (conflict.status_code, conflict.json()["message"]) == (
            409,
            "Chỉ quyết định được phiếu đã mời dạy thử.",
        )
    notices = list(db_session.scalars(select(Notification)))
    assert [(notice.recipient_id, notice.type) for notice in notices] == [
        (tutor.user_id, "ApplicationStatus"),
        (tutor.user_id, "ApplicationStatus"),
    ]


async def test_ac_apply_15_nhan_va_cap_nhat_toan_bo_tin(
    client, db_session, recruitment, make_account
):
    parent, request, candidate = recruitment
    applications = [
        candidate(status)[1]
        for status in ("TrialInvited", "TrialInvited", "Pending", "Viewed", "Withdrawn")
    ]
    winner = applications[0]
    saver = make_account(2)
    saved = await client.put(f"{SAVED}/{request.id}", headers=saver.headers)
    assert saved.status_code == 200, saved.text
    hired = await client.post(f"{APPLICATIONS}/{winner.id}/hire", headers=parent.headers)
    assert hired.status_code == 200, hired.text
    assert hired.json()["data"]["status"] == "Hired"
    assert request.status == "Hired"
    expected = ["Hired", "NotHired", "Rejected", "Rejected", "Withdrawn"]
    assert [row.status for row in applications] == expected
    notices = list(db_session.scalars(select(Notification)))
    assert len(notices) == 4
    assert {notice.recipient_id for notice in notices} == {row.tutor_id for row in applications[:4]}
    assert {notice.type for notice in notices} == {"ApplicationStatus"}
    logs = list(db_session.scalars(select(AuditLog)))
    assert len(logs) == 5
    assert {log.entity_id: log.to_status for log in logs} == {
        request.id: "Hired",
        **{row.id: status for row, status in zip(applications[:4], expected[:4], strict=True)},
    }
    search = await client.get(SEARCH, headers=saver.headers)
    assert search.json()["data"]["items"] == []
    saved = await client.get(SAVED, headers=saver.headers)
    assert saved.json()["data"]["items"][0]["isAvailable"] is False
    for row in applications:
        detail = await client.get(f"{APPLICATIONS}/{row.id}", headers=parent.headers)
        assert detail.status_code == 200, detail.text
        tutor = detail.json()["data"]["tutor"]
        if row.id == winner.id:
            assert tutor["phone"] == "0912345678"
        else:
            assert "phone" not in tutor


async def test_chat_sau_khi_phu_huynh_nhan_gia_su(client, recruitment):  # FR-13, D26
    parent, _, candidate = recruitment
    hired_tutor, hired_application = candidate("TrialInvited")
    other_tutor, other_application = candidate("TrialInvited")
    conversations = "/api/conversations"

    async def open_chat(application_id, headers):
        response = await client.post(
            conversations, json={"applicationId": str(application_id)}, headers=headers
        )
        assert response.status_code == 201, response.text
        return f"{conversations}/{response.json()['data']['id']}"

    hired_chat = await open_chat(hired_application.id, hired_tutor.headers)
    other_chat = await open_chat(other_application.id, other_tutor.headers)
    previous_message = "Em da xac nhan lich day thu."
    before_hire = await client.post(
        f"{other_chat}/messages", json={"content": previous_message}, headers=other_tutor.headers
    )
    assert before_hire.status_code == 201, before_hire.text

    hire = await client.post(f"{APPLICATIONS}/{hired_application.id}/hire", headers=parent.headers)
    assert hire.status_code == 200, hire.text

    for chat, status, can_send in ((hired_chat, "Hired", True), (other_chat, "NotHired", False)):
        detail = await client.get(chat, headers=parent.headers)
        assert detail.status_code == 200, detail.text
        data = detail.json()["data"]
        assert data["applicationStatus"] == status
        assert data["canSend"] is can_send

    sent = await client.post(
        f"{hired_chat}/messages",
        json={"content": "Em se bat dau day."},
        headers=hired_tutor.headers,
    )
    assert sent.status_code == 201, sent.text

    blocked = await client.post(
        f"{other_chat}/messages",
        json={"content": "Em muon tiep tuc trao doi."},
        headers=other_tutor.headers,
    )
    assert blocked.status_code == 409, blocked.text

    for participant in (parent, other_tutor):
        history = await client.get(f"{other_chat}/messages", headers=participant.headers)
        assert history.status_code == 200, history.text
        assert [item["content"] for item in history.json()["data"]["items"]] == [previous_message]


async def test_ac_apply_16_chi_nhan_mot_gia_su_khi_xu_ly_dong_thoi(client, db_session, recruitment):
    bind = db_session.get_bind()
    if bind.dialect.name != "postgresql":
        pytest.skip("Kiểm tra khóa hàng đồng thời trên PostgreSQL.")

    parent, request, candidate = recruitment
    _, first = candidate("TrialInvited")
    _, second = candidate("TrialInvited")
    _, pending = candidate("Pending")
    start = Barrier(2, timeout=10)

    def hire(application_id):
        with Session(bind, autoflush=False, expire_on_commit=False) as session:
            service = ParentCandidateService(
                ParentCandidateRepository(session),
                RecruitmentRepository(session),
                AuditLogService(AuditLogRepository(session)),
                NotificationService(NotificationRepository(session), LoggingEmailSender()),
            )
            start.wait()
            try:
                return service.hire(parent.user_id, application_id).status
            except ConflictError:
                return "Conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(hire, (first.id, second.id)))

    assert sorted(outcomes) == ["Conflict", "Hired"]
    db_session.expire_all()
    applications = db_session.scalars(
        select(TutorApplication).where(TutorApplication.request_id == request.id)
    )
    assert sorted(row.status for row in applications) == ["Hired", "NotHired", "Rejected"]
    conflict = await client.post(
        f"{APPLICATIONS}/{pending.id}/invite-trial",
        headers=parent.headers,
        json={"trialScheduledAtUtc": (NOW + timedelta(days=1)).isoformat()},
    )
    assert (conflict.status_code, conflict.json()["message"]) == (
        409,
        "Tin không còn nhận ứng tuyển.",
    )


async def test_ac_apply_17_phan_quyen_phu_huynh(client, recruitment, make_account):
    _, request, candidate = recruitment
    outsider = make_account(3)
    tutor, pending = candidate("Pending")
    options = {"trialScheduledAtUtc": (NOW + timedelta(days=1)).isoformat()}
    path = f"/api/tutor-requests/{request.id}/applications"
    response = await client.get(path, headers=outsider.headers)
    assert (response.status_code, response.json()["message"]) == (404, "Không tìm thấy tin.")
    url = f"{APPLICATIONS}/{pending.id}"
    responses = [await client.get(url, headers=outsider.headers)]
    for action in ("reject", "invite-trial", "hire", "not-hire"):
        body = options if action == "invite-trial" else None
        responses.append(await client.post(f"{url}/{action}", headers=outsider.headers, json=body))
    for response in responses:
        assert (response.status_code, response.json()["message"]) == (
            404,
            "Không tìm thấy phiếu ứng tuyển.",
        )
    assert (await client.post(f"{url}/hire", headers=tutor.headers)).status_code == 403
    assert (await client.get(path, headers=tutor.headers)).status_code == 403
    assert (
        await client.get(f"{APPLICATIONS}/{uuid4()}", headers=outsider.headers)
    ).status_code == 404
    assert pending.status == "Pending"
