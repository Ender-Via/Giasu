import base64
import struct
import zlib
from datetime import timedelta
from uuid import uuid4

import pytest

from app.db.models import (
    ClassSession,
    Conversation,
    LearningRoadmap,
    Review,
    StudentVerification,
    Tutor,
)
from tests.fakes import PDF_BYTES
from tests.test_tutor_recruitment import APPLICATIONS, NOW, seed_application
from tests.test_tutor_recruitment import profile_factory as profile_factory
from tests.test_tutor_recruitment import requests_factory as requests_factory

pytestmark = pytest.mark.anyio

AVATAR = "/api/tutor-avatars/mine"
TWO_MB = 2 * 1024 * 1024


def make_png(*, interlace=0, rows=None, bad_row=None, extra=b""):
    """Ảnh PNG RGB 3x3 thật.

    `rows` giả lập thiếu điểm ảnh, `bad_row` là dòng có bộ lọc 5 (PNG chỉ cho 0-4), `extra` là loại
    chunk rỗng chèn trước dữ liệu ảnh.
    """

    def chunk(kind, body):
        return (
            struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
        )

    # Adam7 chia ảnh 3x3 thành các dòng có số cột lần lượt như dưới
    widths = [1, 1, 2, 1, 1, 3] if interlace else [3, 3, 3]
    pixels = b"".join(
        (b"\x05" if index == bad_row else b"\x00") + b"\x40\x80\xc0" * width
        for index, width in enumerate(widths[:rows])
    )
    header = struct.pack(">IIBBBBB", 3, 3, 8, 2, 0, 0, interlace)
    body = chunk(b"IHDR", header) + (chunk(extra, b"") if extra else b"")
    body += chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b"")
    return b"\x89PNG\r\n\x1a\n" + body


PNG_BYTES = make_png()
# Ảnh JPEG 2x2 thật
JPEG_BYTES = base64.b64decode(
    "/9j/4AAQSkZJRgABAQEAYABgAAD/2wBDAAMCAgMCAgMDAwMEAwMEBQgFBQQEBQoHBwYIDAoMDAsKCwsNDhIQDQ4R"
    "DgsLEBYQERMUFRUVDA8XGBYUGBIUFRT/2wBDAQMEBAUEBQkFBQkUDQsNFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQU"
    "FBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBT/wAARCAACAAIDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAA"
    "AAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAk"
    "M2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKT"
    "lJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QA"
    "HwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdh"
    "cRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hp"
    "anN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk"
    "5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwD8qqKKKAP/2Q=="
)


async def upload(client, account, name="anh.png", content=PNG_BYTES):
    return await client.put(AVATAR, files={"file": (name, content)}, headers=account.headers)


@pytest.fixture
def relation(db_session, tutor, profile_factory, requests_factory):
    """Gia sư đã được nhận dạy, có lộ trình đang học và hội thoại với phụ huynh."""
    parent, create_request = requests_factory
    request = create_request(status="Hired")
    application = seed_application(db_session, profile_factory(tutor), request, "Hired")
    roadmap = LearningRoadmap(
        id=uuid4(),
        application_id=application.id,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        student_id=request.student_id,
        subject_id=request.subject_id,
        goal="Đạt 8 điểm Toán học kỳ 1.",
        schedule_slots=[{"dayOfWeek": 2, "startTime": "19:00", "endTime": "20:30"}],
        fee_per_session=200_000,
        start_date=NOW.date(),
        status="Active",
        created_at=NOW,
        updated_at=NOW,
    )
    db_session.add(roadmap)
    db_session.flush()
    conversation = Conversation(id=uuid4(), application_id=application.id, created_at=NOW)
    db_session.add(conversation)
    db_session.commit()
    return parent, request, application, roadmap, conversation


async def test_tai_va_doi_anh_dai_dien(client, db_session, tutor, storage):
    empty = await client.get(AVATAR, headers=tutor.headers)
    assert empty.json()["data"] == {"avatarUrl": None}

    first = await upload(client, tutor)
    assert first.status_code == 200, first.text
    first_path = db_session.get(Tutor, tutor.user_id).avatar_file_ref
    assert first_path in first.json()["data"]["avatarUrl"]

    second = await upload(client, tutor, "anh.JPG", JPEG_BYTES)
    db_session.expire_all()
    second_path = db_session.get(Tutor, tutor.user_id).avatar_file_ref
    assert second_path != first_path
    assert second_path in second.json()["data"]["avatarUrl"]
    assert list(storage.objects) == [second_path]
    assert storage.deleted == [first_path]


@pytest.mark.parametrize(
    ("name", "content", "expected"),
    [
        ("cv.pdf", PDF_BYTES, "Ảnh 'cv.pdf' không đúng định dạng JPG hoặc PNG."),
        ("anh.png", JPEG_BYTES, "Ảnh 'anh.png' không đúng định dạng JPG hoặc PNG."),
        ("lon.png", PNG_BYTES + b"0" * TWO_MB, "Ảnh 'lon.png' vượt quá 2 MB."),
    ],
    ids=["pdf", "sai-duoi-tep", "qua-dung-luong"],
)
async def test_anh_khong_hop_le_thi_400(client, tutor, storage, name, content, expected):
    response = await upload(client, tutor, name, content)
    assert (response.status_code, response.json()["errors"]) == (400, [expected])
    assert storage.objects == {}


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("anh.png", PNG_BYTES[:8]),
        ("anh.png", PNG_BYTES[:-1]),
        ("anh.png", PNG_BYTES[:-20]),
        ("anh.png", make_png(rows=2)),
        ("anh.png", PNG_BYTES.replace(b"IDATx", b"IDATy")),
        ("anh.png", make_png(bad_row=0)),
        ("anh.png", make_png(bad_row=2)),
        ("anh.png", make_png(interlace=1, bad_row=0)),
        ("anh.png", make_png(interlace=1, bad_row=3)),
        ("anh.png", make_png(interlace=1, bad_row=5)),
        ("anh.png", make_png(extra=b"ABCD")),
        ("anh.jpg", JPEG_BYTES[:3]),
        ("anh.jpg", JPEG_BYTES[: len(JPEG_BYTES) // 2]),
        ("anh.jpg", JPEG_BYTES[:-2]),
    ],
    ids=[
        "png-8-byte",
        "png-thieu-byte-cuoi",
        "png-cat-giua",
        "png-thieu-diem-anh",
        "png-sai-crc",
        "png-bo-loc-5-dong-dau",
        "png-bo-loc-5-dong-cuoi",
        "png-xen-ke-bo-loc-5-luot-dau",
        "png-xen-ke-bo-loc-5-luot-giua",
        "png-xen-ke-bo-loc-5-luot-cuoi",
        "png-chunk-bat-buoc-la",
        "jpg-3-byte",
        "jpg-cat-nua",
        "jpg-thieu-ket-thuc",
    ],
)
async def test_anh_hong_thi_400_va_giu_nguyen_anh_cu(
    client, db_session, tutor, storage, name, content
):
    assert (await upload(client, tutor)).status_code == 200
    path = db_session.get(Tutor, tutor.user_id).avatar_file_ref
    before = dict(storage.objects)

    response = await upload(client, tutor, name, content)
    assert (response.status_code, response.json()["errors"]) == (
        400,
        [f"Ảnh '{name}' bị hỏng hoặc không đọc được."],
    )
    db_session.expire_all()
    assert db_session.get(Tutor, tutor.user_id).avatar_file_ref == path
    assert (storage.objects, storage.deleted) == (before, [])

    assert (await upload(client, tutor, "moi.png")).status_code == 200
    assert storage.deleted == [path]


async def test_anh_png_xen_ke_va_jpg_co_du_lieu_thua_van_hop_le(client, tutor):
    assert (await upload(client, tutor, "anh.png", make_png(interlace=1))).status_code == 200
    assert (await upload(client, tutor, "anh.jpg", JPEG_BYTES + b"MotionPhoto")).status_code == 200


async def test_thieu_tep_400_va_sai_vai_tro_403(client, tutor, make_account):
    assert (await client.put(AVATAR, headers=tutor.headers)).status_code == 400
    parent = make_account(3)
    assert (await upload(client, parent)).status_code == 403
    assert (await client.get(AVATAR, headers=parent.headers)).status_code == 403


async def test_anh_hien_o_cac_man_hinh_lien_quan(
    client, db_session, tutor, make_account, relation, storage, monkeypatch
):
    parent, request, application, roadmap, conversation = relation
    url = (await upload(client, tutor)).json()["data"]["avatarUrl"]
    admin = make_account(1)
    signing_calls = []
    sign = storage.create_signed_urls
    monkeypatch.setattr(
        storage,
        "create_signed_urls",
        lambda paths, ttl: signing_calls.append(paths) or sign(paths, ttl),
    )

    async def data(path, account=parent):
        response = await client.get(path, headers=account.headers)
        assert response.status_code == 200, response.text
        return response.json()["data"]

    candidates = await data(f"/api/tutor-requests/{request.id}/applications")
    assert candidates["items"][0]["tutor"]["avatarUrl"] == url
    assert (await data(f"{APPLICATIONS}/{application.id}"))["tutor"]["avatarUrl"] == url
    roadmaps = await data("/api/learning-roadmaps/mine")
    assert roadmaps["items"][0]["counterpart"]["avatarUrl"] == url
    detail = await data(f"/api/learning-roadmaps/{roadmap.id}")
    assert detail["relation"]["counterpart"]["avatarUrl"] == url
    conversations = await data("/api/conversations/mine")
    assert conversations["items"][0]["counterpart"]["avatarUrl"] == url
    opened = await data(f"/api/conversations/{conversation.id}")
    assert opened["counterpart"]["avatarUrl"] == url
    profiles = await data("/api/tutor-profiles?status=Approved", admin)
    assert profiles["items"][0]["tutor"]["avatarUrl"] == url
    profile = await data(f"/api/tutor-profiles/{application.profile_id}", admin)
    assert profile["tutor"]["avatarUrl"] == url
    # URL đã ký được dùng lại, không gọi Storage cho mỗi lần tải.
    assert signing_calls == []

    # Phía gia sư nhìn phụ huynh thì không có ảnh.
    mine = await data(f"/api/conversations/{conversation.id}", tutor)
    assert mine["counterpart"]["avatarUrl"] is None
    mine = await data(f"/api/learning-roadmaps/{roadmap.id}", tutor)
    assert mine["relation"]["counterpart"]["avatarUrl"] is None


async def test_loi_ky_url_khong_chan_man_hinh(client, db_session, tutor, relation, storage):
    parent, _, application, _, _ = relation
    db_session.get(Tutor, tutor.user_id).avatar_file_ref = "tutor-avatars/cu.png"
    db_session.commit()
    storage.fail_signing = True
    response = await client.get(f"{APPLICATIONS}/{application.id}", headers=parent.headers)
    assert response.status_code == 200, response.text
    assert response.json()["data"]["tutor"]["avatarUrl"] is None


async def test_chi_tiet_ung_vien_co_truong_so_buoi_va_danh_gia(
    client, db_session, tutor, make_account, relation
):
    parent, _, application, roadmap, _ = relation
    url = f"{APPLICATIONS}/{application.id}"
    before = (await client.get(url, headers=parent.headers)).json()["data"]
    assert (before["university"], before["completedSessions"], before["recentReviews"]) == (
        None,
        0,
        [],
    )

    verification = StudentVerification(
        id=uuid4(),
        tutor_id=tutor.user_id,
        university="Đại học Sư phạm TP. Hồ Chí Minh",
        student_code="SV-BI-MAT-01",
        evidence_file_ref="student-verifications/the.png",
        status="Pending",
        created_at=NOW,
    )
    db_session.add(verification)
    db_session.add(
        Review(
            id=uuid4(),
            roadmap_id=roadmap.id,
            reviewer_id=parent.user_id,
            reviewee_id=tutor.user_id,
            stars=5,
            comment="Dạy dễ hiểu.",
            created_at=NOW,
        )
    )
    # Đánh giá gia sư viết cho phụ huynh không được lẫn vào.
    db_session.add(
        Review(
            id=uuid4(),
            roadmap_id=roadmap.id,
            reviewer_id=tutor.user_id,
            reviewee_id=parent.user_id,
            stars=1,
            created_at=NOW,
        )
    )
    for offset, status in enumerate(("Completed", "Completed", "Cancelled"), start=1):
        start_at = NOW - timedelta(days=offset)
        db_session.add(
            ClassSession(
                id=uuid4(),
                roadmap_id=roadmap.id,
                scheduled_start_at=start_at,
                scheduled_end_at=start_at + timedelta(hours=1),
                status=status,
                created_at=start_at,
                updated_at=start_at,
            )
        )
    tutor_row = db_session.get(Tutor, tutor.user_id)
    tutor_row.verification_status = "Pending"
    db_session.commit()
    pending = (await client.get(url, headers=parent.headers)).json()["data"]
    assert pending["university"] is None

    verification.status = "Verified"
    verification.reviewed_at = NOW
    verification.reviewed_by = make_account(1).user_id
    db_session.get(Tutor, tutor.user_id).verification_status = "Verified"
    db_session.commit()
    response = await client.get(url, headers=parent.headers)
    data = response.json()["data"]
    assert data["university"] == "Đại học Sư phạm TP. Hồ Chí Minh"
    assert "SV-BI-MAT-01" not in response.text
    assert data["completedSessions"] == 2
    assert [(item["stars"], item["comment"]) for item in data["recentReviews"]] == [
        (5, "Dạy dễ hiểu.")
    ]
    assert set(data["recentReviews"][0]) == {"id", "stars", "comment", "createdAtUtc"}
