from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.orm import Session

from app.core.recruitment_status import TutorApplicationStatus
from app.db.models import (
    Conversation,
    Message,
    Student,
    TutorApplication,
    TutorProfile,
    TutorRequest,
    User,
)

pytestmark = pytest.mark.anyio


def _seed_application(
    db_session: Session,
    *,
    tutor_id: UUID,
    parent_id: UUID,
    subject_id: int,
    status: str = "Viewed",
    grade_level: int = 11,
    tutor_name: str = "Nguyễn Văn Gia Sư",
    parent_name: str = "Trần Thị Phụ Huynh",
) -> TutorApplication:
    now = datetime.now(timezone.utc)
    tutor_user = db_session.get(User, tutor_id)
    parent_user = db_session.get(User, parent_id)
    assert tutor_user is not None and parent_user is not None
    tutor_user.full_name = tutor_name
    parent_user.full_name = parent_name

    student = Student(
        id=uuid4(),
        parent_id=parent_id,
        full_name="[TEST] Học sinh Lan",
        grade_level=grade_level,
        created_at=now,
    )
    profile = TutorProfile(
        id=uuid4(),
        tutor_id=tutor_id,
        title="[TEST] Gia sư Toán THPT",
        description="Hồ sơ thử nghiệm.",
        education_level="UpperSecondary",
        teaching_mode="Online",
        province="Hà Nội",
        teaching_wards=[],
        expected_fee_per_session=200_000,
        status="Approved",
        availability="Accepting",
        is_default=False,
        created_at=now,
        updated_at=now,
    )
    request = TutorRequest(
        id=uuid4(),
        parent_id=parent_id,
        student_id=student.id,
        subject_id=subject_id,
        title="[TEST] Tìm gia sư Toán lớp 11",
        education_level="UpperSecondary",
        teaching_mode="Online",
        sessions_per_week=2,
        min_fee=150_000,
        max_fee=250_000,
        requirements="Ôn thi học kỳ.",
        status="Recruiting",
        submitted_at=now,
        created_at=now,
        updated_at=now,
    )
    application = TutorApplication(
        id=uuid4(),
        request_id=request.id,
        tutor_id=tutor_id,
        profile_id=profile.id,
        introduction="Em xin ứng tuyển dạy kèm học sinh.",
        status=status,
        created_at=now,
        updated_at=now,
    )
    db_session.add_all([student, profile, request, application])
    db_session.commit()
    return application


async def test_mo_hoi_thoai_theo_trang_thai_phieu(  # AC-CHAT-01
    client: AsyncClient, db_session: Session, make_account, subjects
) -> None:
    tutor = make_account(2)
    parent = make_account(3)
    p1 = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[0].id,
        status=TutorApplicationStatus.PENDING,
    )
    p2 = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[1].id,
        status=TutorApplicationStatus.VIEWED,
    )
    p3 = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[2].id,
        status=TutorApplicationStatus.REJECTED,
    )

    res_p1 = await client.post(
        "/api/conversations", json={"applicationId": str(p1.id)}, headers=tutor.headers
    )
    assert res_p1.status_code == 409
    assert res_p1.json()["message"] == "Phụ huynh chưa xem phiếu này, chưa nhắn tin được."

    res_p2_first = await client.post(
        "/api/conversations", json={"applicationId": str(p2.id)}, headers=tutor.headers
    )
    assert res_p2_first.status_code == 201
    conv_id = res_p2_first.json()["data"]["id"]
    assert res_p2_first.json()["data"]["applicationId"] == str(p2.id)

    res_p2_second = await client.post(
        "/api/conversations", json={"applicationId": str(p2.id)}, headers=tutor.headers
    )
    assert res_p2_second.status_code == 200
    assert res_p2_second.json()["data"]["id"] == conv_id

    res_p2_parent = await client.post(
        "/api/conversations", json={"applicationId": str(p2.id)}, headers=parent.headers
    )
    assert res_p2_parent.status_code == 200
    assert res_p2_parent.json()["data"]["id"] == conv_id

    res_p3 = await client.post(
        "/api/conversations", json={"applicationId": str(p3.id)}, headers=tutor.headers
    )
    assert res_p3.status_code == 409
    assert res_p3.json()["message"] == "Phiếu đã kết thúc, không mở được hội thoại."


@pytest.mark.parametrize(
    "status", [TutorApplicationStatus.TRIAL_INVITED, TutorApplicationStatus.HIRED]
)
async def test_mo_hoi_thoai_khi_moi_day_thu_hoac_da_nhan(  # D26
    client: AsyncClient, db_session: Session, make_account, subjects, status
) -> None:
    tutor = make_account(2)
    parent = make_account(3)
    application = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[0].id,
        status=status,
    )

    opened = await client.post(
        "/api/conversations", json={"applicationId": str(application.id)}, headers=tutor.headers
    )
    assert opened.status_code == 201, opened.text
    conversation_id = opened.json()["data"]["id"]

    reopened = await client.post(
        "/api/conversations", json={"applicationId": str(application.id)}, headers=parent.headers
    )
    assert reopened.status_code == 200, reopened.text
    assert reopened.json()["data"]["id"] == conversation_id

    detail = await client.get(f"/api/conversations/{conversation_id}", headers=tutor.headers)
    assert detail.status_code == 200, detail.text
    assert detail.json()["data"]["applicationStatus"] == status
    assert detail.json()["data"]["canSend"] is True


async def test_gui_nhan_tin_nhan_va_sap_xep_hoi_thoai(  # AC-CHAT-02
    client: AsyncClient, db_session: Session, make_account, subjects
) -> None:
    tutor = make_account(2)
    parent = make_account(3)
    other_app = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[1].id,
        status=TutorApplicationStatus.TRIAL_INVITED,
        tutor_name="Lê Minh Gia Sư",
        parent_name="Hoàng Lan Phụ Huynh",
    )
    target_app = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[0].id,
        status=TutorApplicationStatus.VIEWED,
        tutor_name="Lê Minh Gia Sư",
        parent_name="Hoàng Lan Phụ Huynh",
    )

    conv_other = await client.post(
        "/api/conversations", json={"applicationId": str(other_app.id)}, headers=tutor.headers
    )
    conv_target = await client.post(
        "/api/conversations", json={"applicationId": str(target_app.id)}, headers=tutor.headers
    )
    target_id = conv_target.json()["data"]["id"]
    other_id = conv_other.json()["data"]["id"]

    # Trước khi có tin nhắn, danh sách vẫn có đủ 2 hội thoại.
    assert conv_target.status_code == 201
    assert conv_other.status_code == 201

    sent = await client.post(
        f"/api/conversations/{target_id}/messages",
        json={"content": "  Chào chị, em dạy thử tối thứ 3 được không?  "},
        headers=tutor.headers,
    )
    assert sent.status_code == 201
    sent_data = sent.json()["data"]
    assert sent_data["content"] == "Chào chị, em dạy thử tối thứ 3 được không?"
    assert sent_data["isMine"] is True

    parent_msgs = await client.get(
        f"/api/conversations/{target_id}/messages", headers=parent.headers
    )
    assert parent_msgs.status_code == 200
    assert parent_msgs.json()["data"]["items"] == [
        {
            "id": sent_data["id"],
            "content": "Chào chị, em dạy thử tối thứ 3 được không?",
            "sentAtUtc": sent_data["sentAtUtc"],
            "isMine": False,
        }
    ]

    after_msgs = await client.get(
        f"/api/conversations/{target_id}/messages",
        params={"after": sent_data["sentAtUtc"]},
        headers=parent.headers,
    )
    assert after_msgs.status_code == 200
    assert after_msgs.json()["data"]["items"] == []

    # Hội thoại có tin nhắn mới nhất lên đầu danh sách của cả hai bên.
    tutor_mine = await client.get("/api/conversations/mine", headers=tutor.headers)
    parent_mine = await client.get("/api/conversations/mine", headers=parent.headers)
    assert tutor_mine.status_code == 200
    assert tutor_mine.json()["data"]["totalCount"] == 2
    assert tutor_mine.json()["data"]["items"][0]["id"] == target_id
    assert tutor_mine.json()["data"]["items"][1]["id"] == other_id
    assert tutor_mine.json()["data"]["items"][0]["lastMessage"]["isMine"] is True
    assert tutor_mine.json()["data"]["items"][0]["counterpart"] == {
        "fullName": "Hoàng Lan Phụ Huynh",
        "role": "Parent",
        "avatarUrl": None,
    }

    assert parent_mine.json()["data"]["items"][0]["id"] == target_id
    assert parent_mine.json()["data"]["items"][0]["lastMessage"]["isMine"] is False
    assert parent_mine.json()["data"]["items"][0]["counterpart"] == {
        "fullName": "Lê Minh Gia Sư",
        "role": "Tutor",
        "avatarUrl": None,
    }

    # Không phát sinh thông báo khi gửi tin nhắn.
    parent_notis = await client.get("/api/notifications", headers=parent.headers)
    assert parent_notis.json()["data"]["totalCount"] == 0


async def test_noi_dung_sai_va_bo_qua_sender_id(  # AC-CHAT-03
    client: AsyncClient, db_session: Session, make_account, subjects
) -> None:
    tutor = make_account(2)
    parent = make_account(3)
    other = make_account(2)
    app = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[0].id,
        status=TutorApplicationStatus.VIEWED,
    )
    conv_id = (
        await client.post(
            "/api/conversations", json={"applicationId": str(app.id)}, headers=tutor.headers
        )
    ).json()["data"]["id"]

    blank_res = await client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"content": "    \n\t  "},
        headers=tutor.headers,
    )
    assert blank_res.status_code == 400

    too_long_res = await client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"content": "a" * 2001},
        headers=tutor.headers,
    )
    assert too_long_res.status_code == 400
    assert db_session.query(Message).count() == 0

    spoof_res = await client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"content": "Xin chào phụ huynh.", "senderId": str(other.user_id)},
        headers=tutor.headers,
    )
    assert spoof_res.status_code == 201
    assert spoof_res.json()["data"]["isMine"] is True
    saved = db_session.get(Message, UUID(spoof_res.json()["data"]["id"]))
    assert saved is not None
    assert saved.sender_id == tutor.user_id


async def test_hoi_thoai_chi_doc_khi_phieu_ket_thuc(  # AC-CHAT-04
    client: AsyncClient, db_session: Session, make_account, subjects
) -> None:
    tutor = make_account(2)
    parent = make_account(3)
    app = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[0].id,
        status=TutorApplicationStatus.TRIAL_INVITED,
    )
    conv_id = (
        await client.post(
            "/api/conversations", json={"applicationId": str(app.id)}, headers=tutor.headers
        )
    ).json()["data"]["id"]

    for i in range(3):
        res = await client.post(
            f"/api/conversations/{conv_id}/messages",
            json={"content": f"Tin nhắn số {i + 1}"},
            headers=tutor.headers,
        )
        assert res.status_code == 201

    app_row = db_session.get(TutorApplication, app.id)
    assert app_row is not None
    app_row.status = TutorApplicationStatus.NOT_HIRED
    db_session.commit()

    detail = await client.get(f"/api/conversations/{conv_id}", headers=tutor.headers)
    assert detail.status_code == 200
    assert detail.json()["data"]["canSend"] is False
    assert detail.json()["data"]["applicationStatus"] == TutorApplicationStatus.NOT_HIRED

    msgs = await client.get(f"/api/conversations/{conv_id}/messages", headers=parent.headers)
    assert msgs.status_code == 200
    assert len(msgs.json()["data"]["items"]) == 3

    blocked = await client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"content": "Nhắn thêm sau khi phiếu đóng."},
        headers=tutor.headers,
    )
    assert blocked.status_code == 409
    assert blocked.json()["message"] == "Hội thoại đã đóng vì phiếu ứng tuyển đã kết thúc."


async def test_phan_trang_tin_cu_va_gioi_han_limit(  # AC-CHAT-05
    client: AsyncClient, db_session: Session, make_account, subjects
) -> None:
    tutor = make_account(2)
    parent = make_account(3)
    app = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[0].id,
        status=TutorApplicationStatus.HIRED,
    )
    conv_id = UUID(
        (
            await client.post(
                "/api/conversations", json={"applicationId": str(app.id)}, headers=tutor.headers
            )
        ).json()["data"]["id"]
    )

    base_time = datetime(2026, 12, 1, 8, 0, 0, tzinfo=timezone.utc)
    db_session.add_all(
        [
            Message(
                id=uuid4(),
                conversation_id=conv_id,
                sender_id=tutor.user_id if i % 2 == 0 else parent.user_id,
                content=f"Tin {i:03d}",
                sent_at=base_time + timedelta(seconds=i),
            )
            for i in range(120)
        ]
    )
    db_session.commit()

    page_1 = await client.get(f"/api/conversations/{conv_id}/messages", headers=tutor.headers)
    assert page_1.status_code == 200
    data_1 = page_1.json()["data"]
    assert data_1["hasMore"] is True
    assert len(data_1["items"]) == 50
    assert data_1["items"][0]["content"] == "Tin 070"
    assert data_1["items"][-1]["content"] == "Tin 119"

    oldest_sent_at = data_1["items"][0]["sentAtUtc"]
    page_2 = await client.get(
        f"/api/conversations/{conv_id}/messages",
        params={"before": oldest_sent_at},
        headers=tutor.headers,
    )
    assert page_2.status_code == 200
    data_2 = page_2.json()["data"]
    assert data_2["hasMore"] is True
    assert len(data_2["items"]) == 50
    assert data_2["items"][0]["content"] == "Tin 020"
    assert data_2["items"][-1]["content"] == "Tin 069"

    page_3 = await client.get(
        f"/api/conversations/{conv_id}/messages",
        params={"before": data_2["items"][0]["sentAtUtc"]},
        headers=tutor.headers,
    )
    assert page_3.status_code == 200
    data_3 = page_3.json()["data"]
    assert data_3["hasMore"] is False
    assert len(data_3["items"]) == 20
    assert data_3["items"][0]["content"] == "Tin 000"
    assert data_3["items"][-1]["content"] == "Tin 019"

    invalid_limit = await client.get(
        f"/api/conversations/{conv_id}/messages",
        params={"limit": 101},
        headers=tutor.headers,
    )
    assert invalid_limit.status_code == 400


async def test_chi_hai_ben_cua_phieu_va_chan_admin(  # AC-CHAT-06
    client: AsyncClient, db_session: Session, make_account, subjects
) -> None:
    admin = make_account(1)
    tutor_a = make_account(2)
    tutor_b = make_account(2)
    parent = make_account(3)
    app_a = _seed_application(
        db_session,
        tutor_id=tutor_a.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[0].id,
        status=TutorApplicationStatus.VIEWED,
    )
    conv_id = (
        await client.post(
            "/api/conversations", json={"applicationId": str(app_a.id)}, headers=tutor_a.headers
        )
    ).json()["data"]["id"]

    res_msgs = await client.get(f"/api/conversations/{conv_id}/messages", headers=tutor_b.headers)
    assert res_msgs.status_code == 404
    assert res_msgs.json()["message"] == "Không tìm thấy hội thoại."

    res_send = await client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"content": "Gửi ké vào hội thoại người khác."},
        headers=tutor_b.headers,
    )
    assert res_send.status_code == 404
    assert res_send.json()["message"] == "Không tìm thấy hội thoại."

    res_open = await client.post(
        "/api/conversations", json={"applicationId": str(app_a.id)}, headers=tutor_b.headers
    )
    assert res_open.status_code == 404
    assert res_open.json()["message"] == "Không tìm thấy phiếu ứng tuyển."

    res_list_b = await client.get("/api/conversations/mine", headers=tutor_b.headers)
    assert res_list_b.status_code == 200
    assert res_list_b.json()["data"]["totalCount"] == 0

    res_admin = await client.get("/api/conversations/mine", headers=admin.headers)
    assert res_admin.status_code == 403
    assert db_session.query(Conversation).count() == 1


async def test_api_phieu_ung_tuyen_tra_them_conversation_id(  # FR-14
    client: AsyncClient, db_session: Session, make_account, subjects
) -> None:
    tutor = make_account(2)
    parent = make_account(3)
    app = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[0].id,
        status=TutorApplicationStatus.VIEWED,
    )

    before_mine = await client.get("/api/tutor-applications/mine", headers=tutor.headers)
    before_detail = await client.get(f"/api/tutor-applications/{app.id}", headers=tutor.headers)
    assert before_mine.status_code == 200
    assert before_mine.json()["data"]["items"][0]["conversationId"] is None
    assert before_detail.status_code == 200
    assert before_detail.json()["data"]["conversationId"] is None

    opened = await client.post(
        "/api/conversations", json={"applicationId": str(app.id)}, headers=tutor.headers
    )
    assert opened.status_code == 201
    conv_id = opened.json()["data"]["id"]

    after_mine = await client.get("/api/tutor-applications/mine", headers=tutor.headers)
    after_detail = await client.get(f"/api/tutor-applications/{app.id}", headers=tutor.headers)
    parent_list = await client.get(
        f"/api/tutor-requests/{app.request_id}/applications", headers=parent.headers
    )
    parent_detail = await client.get(f"/api/tutor-applications/{app.id}", headers=parent.headers)
    assert after_mine.status_code == 200
    assert after_mine.json()["data"]["items"][0]["conversationId"] == conv_id
    assert after_detail.status_code == 200
    assert after_detail.json()["data"]["conversationId"] == conv_id
    assert parent_list.status_code == 200
    assert parent_list.json()["data"]["items"][0]["conversationId"] == conv_id
    assert parent_detail.status_code == 200
    assert parent_detail.json()["data"]["conversationId"] == conv_id


async def test_cursor_after_before_va_trung_moc_sent_at(  # FR-14, D12
    client: AsyncClient, db_session: Session, make_account, subjects
) -> None:
    tutor = make_account(2)
    parent = make_account(3)
    app = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[0].id,
        status=TutorApplicationStatus.VIEWED,
    )
    conv_id = UUID(
        (
            await client.post(
                "/api/conversations", json={"applicationId": str(app.id)}, headers=tutor.headers
            )
        ).json()["data"]["id"]
    )

    same_time = datetime(2026, 12, 2, 10, 0, 0, tzinfo=timezone.utc)
    msg_ids = sorted([uuid4(), uuid4(), uuid4()])
    db_session.add_all(
        [
            Message(
                id=msg_id,
                conversation_id=conv_id,
                sender_id=tutor.user_id,
                content=f"Burst {idx}",
                sent_at=same_time,
            )
            for idx, msg_id in enumerate(msg_ids)
        ]
    )
    db_session.commit()

    # Hai tin trùng sent_at ở ranh giới trang: dùng beforeId / afterId để không bỏ sót.
    page_last = await client.get(
        f"/api/conversations/{conv_id}/messages",
        params={"limit": 2},
        headers=tutor.headers,
    )
    assert page_last.status_code == 200
    assert page_last.json()["data"]["hasMore"] is True
    assert [item["id"] for item in page_last.json()["data"]["items"]] == [
        str(msg_ids[1]),
        str(msg_ids[2]),
    ]

    prev_page = await client.get(
        f"/api/conversations/{conv_id}/messages",
        params={
            "before": page_last.json()["data"]["items"][0]["sentAtUtc"],
            "beforeId": page_last.json()["data"]["items"][0]["id"],
            "limit": 2,
        },
        headers=tutor.headers,
    )
    assert prev_page.status_code == 200
    assert prev_page.json()["data"]["hasMore"] is False
    assert [item["id"] for item in prev_page.json()["data"]["items"]] == [str(msg_ids[0])]

    next_page = await client.get(
        f"/api/conversations/{conv_id}/messages",
        params={
            "after": prev_page.json()["data"]["items"][0]["sentAtUtc"],
            "afterId": prev_page.json()["data"]["items"][0]["id"],
            "limit": 2,
        },
        headers=tutor.headers,
    )
    assert next_page.status_code == 200
    assert [item["id"] for item in next_page.json()["data"]["items"]] == [
        str(msg_ids[1]),
        str(msg_ids[2]),
    ]

    both_cursors = await client.get(
        f"/api/conversations/{conv_id}/messages",
        params={"after": same_time.isoformat(), "before": same_time.isoformat()},
        headers=tutor.headers,
    )
    assert both_cursors.status_code == 400

    zero_limit = await client.get(
        f"/api/conversations/{conv_id}/messages",
        params={"limit": 0},
        headers=tutor.headers,
    )
    assert zero_limit.status_code == 400

    orphan_id = await client.get(
        f"/api/conversations/{conv_id}/messages",
        params={"afterId": str(msg_ids[0])},
        headers=tutor.headers,
    )
    assert orphan_id.status_code == 400
