from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import NotificationType, ViolationCategory, ViolationReportStatus
from app.core.file_validation import MAX_EVIDENCE_BYTES
from app.db.models import (
    AuditLog,
    Student,
    TutorApplication,
    TutorProfile,
    TutorRequest,
    User,
    ViolationEvidence,
    ViolationReport,
)
from tests.fakes import DOCX_BYTES, JPEG_BYTES, PDF_BYTES, PNG_BYTES

pytestmark = pytest.mark.anyio


def _seed_application(
    db_session: Session,
    *,
    tutor_id: UUID,
    parent_id: UUID,
    subject_id: int,
    status: str = "TrialInvited",
    tutor_name: str = "Nguyễn Gia Sư",
    parent_name: str = "Trần Phụ Huynh",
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
        full_name="[TEST] Học sinh Minh",
        grade_level=10,
        created_at=now,
    )
    profile = TutorProfile(
        id=uuid4(),
        tutor_id=tutor_id,
        title="[TEST] Gia sư Toán",
        description="Hồ sơ thử nghiệm.",
        education_level="UpperSecondary",
        teaching_mode="Online",
        province="TP. Hồ Chí Minh",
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
        title="[TEST] Tìm gia sư Toán lớp 10",
        education_level="UpperSecondary",
        teaching_mode="Online",
        sessions_per_week=2,
        min_fee=150_000,
        max_fee=250_000,
        requirements="Dạy chắc cơ bản.",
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


async def test_gui_bao_cao_vi_pham_thanh_cong_va_bo_qua_truong_nhay_cam(  # AC-VIOLATION-01
    client: AsyncClient, db_session: Session, make_account, subjects, storage
) -> None:
    admin_1 = make_account(1)
    admin_2 = make_account(1)
    tutor = make_account(2)
    parent = make_account(3)
    stranger = make_account(2)
    application = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[0].id,
        status="TrialInvited",
        tutor_name="Lê Văn Gia Sư",
        parent_name="Phạm Thị Phụ Huynh",
    )

    response = await client.post(
        "/api/violation-reports",
        data={
            "applicationId": str(application.id),
            "category": ViolationCategory.NO_SHOW,
            "description": "  Gia sư không đến buổi dạy thử, không báo trước.  ",
            "reportedUserId": str(stranger.user_id),
            "status": ViolationReportStatus.RESOLVED,
        },
        files=[
            ("files", ("bang-chung-1.jpg", JPEG_BYTES, "image/jpeg")),
            ("files", ("bang-chung-2.jpg", JPEG_BYTES, "image/jpeg")),
        ],
        headers=parent.headers,
    )

    assert response.status_code == 201, response.text
    created = response.json()["data"]
    assert created["status"] == ViolationReportStatus.SUBMITTED
    report_id = UUID(created["id"])

    saved = db_session.get(ViolationReport, report_id)
    assert saved is not None
    assert saved.reporter_id == parent.user_id
    assert saved.reported_user_id == tutor.user_id
    assert saved.status == ViolationReportStatus.SUBMITTED
    assert saved.description == "Gia sư không đến buổi dạy thử, không báo trước."
    assert len(saved.evidences) == 2
    assert len(storage.objects) == 2

    audit = db_session.scalar(
        select(AuditLog).where(
            AuditLog.entity == "ViolationReport",
            AuditLog.entity_id == report_id,
        )
    )
    assert audit is not None
    assert audit.actor_id == parent.user_id
    assert audit.from_status is None
    assert audit.to_status == ViolationReportStatus.SUBMITTED

    for admin in (admin_1, admin_2):
        notis = await client.get("/api/notifications", headers=admin.headers)
        assert notis.json()["data"]["totalCount"] == 1
        item = notis.json()["data"]["items"][0]
        assert item["type"] == NotificationType.VIOLATION
        assert item["link"] == "/admin/violations"

    tutor_notis = await client.get("/api/notifications", headers=tutor.headers)
    assert tutor_notis.json()["data"]["totalCount"] == 0

    mine = await client.get("/api/violation-reports/mine", headers=parent.headers)
    assert mine.status_code == 200
    assert mine.json()["data"]["totalCount"] == 1
    row = mine.json()["data"]["items"][0]
    assert row["id"] == str(report_id)
    assert row["category"] == ViolationCategory.NO_SHOW
    assert row["status"] == ViolationReportStatus.SUBMITTED
    assert row["reportedUserName"] == "Lê Văn Gia Sư"


async def test_bao_cao_sai_du_lieu_tra_400_va_khong_luu_storage(  # AC-VIOLATION-02
    client: AsyncClient, db_session: Session, make_account, subjects, storage
) -> None:
    tutor = make_account(2)
    parent = make_account(3)
    application = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[0].id,
    )

    bad_cases = [
        (
            {
                "applicationId": str(application.id),
                "category": "Spam",
                "description": "Mô tả hợp lệ đủ hai mươi ký tự.",
            },
            [],
        ),
        (
            {
                "applicationId": str(application.id),
                "category": ViolationCategory.OTHER,
                "description": "1234567890123456789",
            },
            [],
        ),
        (
            {
                "applicationId": str(application.id),
                "category": ViolationCategory.OTHER,
                "description": "Mô tả hợp lệ đủ hai mươi ký tự.",
            },
            [("files", (f"anh-{i}.jpg", JPEG_BYTES, "image/jpeg")) for i in range(6)],
        ),
        (
            {
                "applicationId": str(application.id),
                "category": ViolationCategory.HARASSMENT,
                "description": "Mô tả hợp lệ đủ hai mươi ký tự.",
            },
            [
                ("files", ("hop-le.jpg", JPEG_BYTES, "image/jpeg")),
                (
                    "files",
                    (
                        "tai-lieu.docx",
                        DOCX_BYTES,
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    ),
                ),
            ],
        ),
        (
            {
                "applicationId": str(application.id),
                "category": ViolationCategory.PAYMENT,
                "description": "Mô tả hợp lệ đủ hai mươi ký tự.",
            },
            [("files", ("qua-lon.pdf", b"%PDF-" + b"0" * MAX_EVIDENCE_BYTES, "application/pdf"))],
        ),
    ]

    for form_data, files in bad_cases:
        res = await client.post(
            "/api/violation-reports",
            data=form_data,
            files=files,
            headers=tutor.headers,
        )
        assert res.status_code == 400
        assert res.json()["errors"]

    assert db_session.query(ViolationReport).count() == 0
    assert len(storage.objects) == 0


async def test_chi_bao_cao_phieu_cua_minh_khong_trung_va_chan_admin(  # AC-VIOLATION-03
    client: AsyncClient, db_session: Session, make_account, subjects
) -> None:
    admin = make_account(1)
    tutor = make_account(2)
    other_tutor = make_account(2)
    parent = make_account(3)

    app_rejected = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[0].id,
        status="Rejected",
    )
    app_viewed = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[1].id,
        status="Viewed",
    )
    app_other = _seed_application(
        db_session,
        tutor_id=other_tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[2].id,
        status="Viewed",
    )

    res_rejected_app = await client.post(
        "/api/violation-reports",
        data={
            "applicationId": str(app_rejected.id),
            "category": ViolationCategory.FRAUD,
            "description": "Phụ huynh yêu cầu đóng phí giữ chỗ trước khi dạy.",
        },
        headers=tutor.headers,
    )
    assert res_rejected_app.status_code == 201

    res_first = await client.post(
        "/api/violation-reports",
        data={
            "applicationId": str(app_viewed.id),
            "category": ViolationCategory.PAYMENT,
            "description": "Phụ huynh chậm thanh toán học phí quá hạn.",
        },
        headers=tutor.headers,
    )
    assert res_first.status_code == 201

    res_duplicate = await client.post(
        "/api/violation-reports",
        data={
            "applicationId": str(app_viewed.id),
            "category": ViolationCategory.PAYMENT,
            "description": "Gửi lại lần hai khi báo cáo trước vẫn đang xử lý.",
        },
        headers=tutor.headers,
    )
    assert res_duplicate.status_code == 409
    assert res_duplicate.json()["message"] == "Bạn đã có báo cáo đang xử lý cho phiếu này."

    res_other = await client.post(
        "/api/violation-reports",
        data={
            "applicationId": str(app_other.id),
            "category": ViolationCategory.OTHER,
            "description": "Báo cáo phiếu ứng tuyển không thuộc về mình.",
        },
        headers=tutor.headers,
    )
    assert res_other.status_code == 404
    assert res_other.json()["message"] == "Không tìm thấy phiếu ứng tuyển."

    res_admin = await client.post(
        "/api/violation-reports",
        data={
            "applicationId": str(app_viewed.id),
            "category": ViolationCategory.OTHER,
            "description": "Admin không được tự gửi báo cáo vi phạm.",
        },
        headers=admin.headers,
    )
    assert res_admin.status_code == 403


async def test_bo_sung_minh_chung_dung_trang_thai_va_gioi_han_5_tep(  # AC-VIOLATION-04
    client: AsyncClient, db_session: Session, make_account, subjects, storage
) -> None:
    admin = make_account(1)
    tutor = make_account(2)
    parent = make_account(3)
    app_r = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[0].id,
    )
    app_s = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[1].id,
    )

    res_r = await client.post(
        "/api/violation-reports",
        data={
            "applicationId": str(app_r.id),
            "category": ViolationCategory.NO_SHOW,
            "description": "Gia sư vắng mặt buổi dạy thử không báo trước.",
        },
        files=[("files", (f"mc-{i}.png", PNG_BYTES, "image/png")) for i in range(4)],
        headers=parent.headers,
    )
    assert res_r.status_code == 201
    report_r_id = UUID(res_r.json()["data"]["id"])

    res_s = await client.post(
        "/api/violation-reports",
        data={
            "applicationId": str(app_s.id),
            "category": ViolationCategory.OTHER,
            "description": "Báo cáo vẫn đang ở trạng thái Submitted ban đầu.",
        },
        headers=parent.headers,
    )
    assert res_s.status_code == 201
    report_s_id = UUID(res_s.json()["data"]["id"])

    # Giả lập Admin đã chuyển R sang NeedMoreEvidence ở FR-31.
    report_r = db_session.get(ViolationReport, report_r_id)
    assert report_r is not None
    report_r.status = ViolationReportStatus.NEED_MORE_EVIDENCE
    report_r.evidence_request = "Cần ảnh chụp tin nhắn hẹn giờ."
    db_session.commit()

    # Đã có 4 tệp, bổ sung thêm 2 tệp -> 409, không thay đổi R và không lưu tệp mới.
    too_many = await client.post(
        f"/api/violation-reports/{report_r_id}/supplement",
        data={"note": "Đính kèm thêm hai ảnh."},
        files=[
            ("files", ("them-1.jpg", JPEG_BYTES, "image/jpeg")),
            ("files", ("them-2.jpg", JPEG_BYTES, "image/jpeg")),
        ],
        headers=parent.headers,
    )
    assert too_many.status_code == 409
    assert len(storage.objects) == 4
    db_session.expire_all()
    assert db_session.get(ViolationReport, report_r_id).status == (
        ViolationReportStatus.NEED_MORE_EVIDENCE
    )

    # Bổ sung 1 tệp -> 200, R thành Submitted, tổng 5 tệp, Admin nhận thông báo mới.
    ok_res = await client.post(
        f"/api/violation-reports/{report_r_id}/supplement",
        data={"note": "  Đính kèm ảnh chụp tin nhắn hẹn giờ.  "},
        files=[("files", ("them-1.pdf", PDF_BYTES, "application/pdf"))],
        headers=parent.headers,
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["data"]["status"] == ViolationReportStatus.SUBMITTED
    db_session.expire_all()
    updated_r = db_session.get(ViolationReport, report_r_id)
    assert updated_r is not None
    assert updated_r.status == ViolationReportStatus.SUBMITTED
    assert updated_r.supplement_note == "Đính kèm ảnh chụp tin nhắn hẹn giờ."
    assert len(updated_r.evidences) == 5
    assert len(storage.objects) == 5

    admin_notis = await client.get("/api/notifications", headers=admin.headers)
    assert admin_notis.json()["data"]["totalCount"] == 3

    # Báo cáo S ở Submitted -> 409
    wrong_status = await client.post(
        f"/api/violation-reports/{report_s_id}/supplement",
        data={"note": "Bổ sung khi chưa được yêu cầu."},
        headers=parent.headers,
    )
    assert wrong_status.status_code == 409
    assert wrong_status.json()["message"] == "Báo cáo không ở trạng thái cần bổ sung."


async def test_nguoi_bao_cao_chi_thay_bao_cao_cua_minh_va_khong_thay_che_tai(  # AC-VIOLATION-05
    client: AsyncClient, db_session: Session, make_account, subjects, storage
) -> None:
    tutor = make_account(2)
    parent = make_account(3)
    application = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[0].id,
    )

    res = await client.post(
        "/api/violation-reports",
        data={
            "applicationId": str(application.id),
            "category": ViolationCategory.NO_SHOW,
            "description": "Gia sư hủy sát giờ không lý do chính đáng.",
        },
        files=[("files", ("anh.jpg", JPEG_BYTES, "image/jpeg"))],
        headers=parent.headers,
    )
    assert res.status_code == 201
    report_id = UUID(res.json()["data"]["id"])

    now = datetime.now(timezone.utc)
    report = db_session.get(ViolationReport, report_id)
    assert report is not None
    report.status = ViolationReportStatus.RESOLVED
    report.resolution = "Xác nhận gia sư vi phạm quy chế bỏ buổi."
    report.resolved_at = now
    report.updated_at = now
    db_session.commit()

    detail_u = await client.get(f"/api/violation-reports/{report_id}", headers=parent.headers)
    assert detail_u.status_code == 200
    data = detail_u.json()["data"]
    assert data["resolution"] == "Xác nhận gia sư vi phạm quy chế bỏ buổi."
    assert len(data["evidences"]) == 1
    assert "expiresIn=3600" in data["evidences"][0]["url"]
    assert "sanctionType" not in data
    assert "sanction" not in data

    detail_v = await client.get(f"/api/violation-reports/{report_id}", headers=tutor.headers)
    assert detail_v.status_code == 404
    assert detail_v.json()["message"] == "Không tìm thấy báo cáo vi phạm."

    mine_v = await client.get("/api/violation-reports/mine", headers=tutor.headers)
    assert mine_v.status_code == 200
    assert mine_v.json()["data"]["totalCount"] == 0


async def test_don_tep_khi_loi_db_va_khong_lo_bo_sung_cho_nguoi_khac(
    client: AsyncClient, db_session: Session, make_account, subjects, storage, monkeypatch
) -> None:
    tutor = make_account(2)
    parent = make_account(3)
    application = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[0].id,
    )

    # Giả lập request khác chèn báo cáo trong lúc Storage đang upload.
    def _insert_concurrent() -> None:
        now = datetime.now(timezone.utc)
        db_session.add(
            ViolationReport(
                id=uuid4(),
                reporter_id=parent.user_id,
                reported_user_id=tutor.user_id,
                application_id=application.id,
                category=ViolationCategory.OTHER,
                description="Báo cáo đồng thời chèn trước khi commit.",
                status=ViolationReportStatus.SUBMITTED,
                created_at=now - timedelta(seconds=1),
                updated_at=now - timedelta(seconds=1),
            )
        )
        db_session.commit()

    storage.on_upload = _insert_concurrent
    conflict_res = await client.post(
        "/api/violation-reports",
        data={
            "applicationId": str(application.id),
            "category": ViolationCategory.NO_SHOW,
            "description": "Báo cáo gửi song song với một request khác.",
        },
        files=[("files", ("anh.jpg", JPEG_BYTES, "image/jpeg"))],
        headers=parent.headers,
    )
    assert conflict_res.status_code == 409
    assert len(storage.objects) == 0
    assert len(storage.deleted) == 1

    # Người bị báo cáo không thể bổ sung vào báo cáo của người báo cáo.
    existing = db_session.scalar(select(ViolationReport))
    assert existing is not None
    existing.status = ViolationReportStatus.NEED_MORE_EVIDENCE
    db_session.commit()

    other_supp = await client.post(
        f"/api/violation-reports/{existing.id}/supplement",
        data={"note": "Thử bổ sung trái phép."},
        headers=tutor.headers,
    )
    assert other_supp.status_code == 404
    assert db_session.query(ViolationEvidence).count() == 0


async def test_bo_sung_0_tep_loi_400_6_tep_va_loi_ky_url_tra_none(  # FR-30, D16
    client: AsyncClient, db_session: Session, make_account, subjects, storage
) -> None:
    tutor = make_account(2)
    parent = make_account(3)
    application = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[0].id,
    )

    created = await client.post(
        "/api/violation-reports",
        data={
            "applicationId": str(application.id),
            "category": ViolationCategory.HARASSMENT,
            "description": "Báo cáo ban đầu chưa đính kèm tệp minh chứng.",
        },
        headers=parent.headers,
    )
    assert created.status_code == 201
    report_id = UUID(created.json()["data"]["id"])

    report = db_session.get(ViolationReport, report_id)
    assert report is not None
    report.status = ViolationReportStatus.NEED_MORE_EVIDENCE
    db_session.commit()

    # note sai + 6 tệp -> 400 có cả lỗi ghi chú và lỗi vượt 5 tệp.
    bad_note_and_files = await client.post(
        f"/api/violation-reports/{report_id}/supplement",
        data={"note": "   "},
        files=[("files", (f"f-{i}.jpg", JPEG_BYTES, "image/jpeg")) for i in range(6)],
        headers=parent.headers,
    )
    assert bad_note_and_files.status_code == 400
    assert len(bad_note_and_files.json()["errors"]) == 2

    # Báo cáo 0 tệp nhưng gửi 6 tệp trong 1 lượt -> 400.
    six_files = await client.post(
        f"/api/violation-reports/{report_id}/supplement",
        data={"note": "Gửi quá 5 tệp trong một lượt."},
        files=[("files", (f"f-{i}.jpg", JPEG_BYTES, "image/jpeg")) for i in range(6)],
        headers=parent.headers,
    )
    assert six_files.status_code == 400

    # Bổ sung 0 tệp + note hợp lệ -> 200.
    zero_files_ok = await client.post(
        f"/api/violation-reports/{report_id}/supplement",
        data={"note": "Giải trình rõ sự việc không kèm tệp mới."},
        headers=parent.headers,
    )
    assert zero_files_ok.status_code == 200
    assert zero_files_ok.json()["data"]["status"] == ViolationReportStatus.SUBMITTED

    # Ký URL lỗi trên Storage khi có tệp minh chứng -> url là None thay vì "".
    report_with_file = await client.post(
        "/api/violation-reports",
        data={
            "applicationId": str(
                _seed_application(
                    db_session,
                    tutor_id=tutor.user_id,
                    parent_id=parent.user_id,
                    subject_id=subjects[1].id,
                ).id
            ),
            "category": ViolationCategory.OTHER,
            "description": "Báo cáo có tệp để kiểm tra lỗi ký URL.",
        },
        files=[("files", ("anh.jpg", JPEG_BYTES, "image/jpeg"))],
        headers=parent.headers,
    )
    assert report_with_file.status_code == 201
    storage.fail_signing = True
    detail = await client.get(
        f"/api/violation-reports/{report_with_file.json()['data']['id']}",
        headers=parent.headers,
    )
    assert detail.status_code == 200
    assert detail.json()["data"]["evidences"][0]["url"] is None
