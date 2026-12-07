from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import (
    NotificationType,
    SanctionType,
    ViolationCategory,
    ViolationReportStatus,
)
from app.core.email_sender import LoggingEmailSender
from app.core.file_validation import MAX_EVIDENCE_BYTES
from app.db.models import (
    AccountSanction,
    AuditLog,
    Conversation,
    Message,
    Notification,
    Student,
    TutorApplication,
    TutorProfile,
    TutorRequest,
    User,
    ViolationEvidence,
    ViolationReport,
)
from app.repositories.audit_logs import AuditLogRepository
from app.repositories.notifications import NotificationRepository
from app.repositories.violation_reports import ViolationReportRepository
from app.schemas.violation_reports import DismissViolationBody, ResolveViolationBody
from app.services.audit_logs import AuditLogService
from app.services.errors import ConflictError
from app.services.notifications import NotificationService
from app.services.violation_reports import ViolationReportService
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


async def test_admin_tra_cuu_bao_cao_va_tin_nhan_hoi_thoai(  # AC-VIOLATION-06
    client: AsyncClient, db_session: Session, make_account, subjects, storage
) -> None:
    admin = make_account(1)
    tutor = make_account(2)
    parent = make_account(3)
    other_parent = make_account(3)

    app1 = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[0].id,
        tutor_name="Lê Gia Sư",
        parent_name="Nguyễn Phụ Huynh 1",
    )
    app2 = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=other_parent.user_id,
        subject_id=subjects[1].id,
        tutor_name="Lê Gia Sư",
        parent_name="Trần Phụ Huynh 2",
    )
    app_old = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[2].id,
        tutor_name="Lê Gia Sư",
        parent_name="Nguyễn Phụ Huynh 1",
    )
    app_too_old = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=other_parent.user_id,
        subject_id=subjects[3].id,
        tutor_name="Lê Gia Sư",
        parent_name="Trần Phụ Huynh 2",
    )
    app_need = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[4].id,
        tutor_name="Lê Gia Sư",
        parent_name="Nguyễn Phụ Huynh 1",
    )

    now = datetime.now(timezone.utc)
    r_old = ViolationReport(
        id=uuid4(),
        reporter_id=parent.user_id,
        reported_user_id=tutor.user_id,
        application_id=app_old.id,
        category=ViolationCategory.NO_SHOW,
        description="Báo cáo đã xử lý cách đây 60 ngày.",
        status=ViolationReportStatus.RESOLVED,
        resolution="Đã ghi nhận vi phạm.",
        handled_by=admin.user_id,
        created_at=now - timedelta(days=61),
        updated_at=now - timedelta(days=60),
        resolved_at=now - timedelta(days=60),
    )
    r_too_old = ViolationReport(
        id=uuid4(),
        reporter_id=other_parent.user_id,
        reported_user_id=tutor.user_id,
        application_id=app_too_old.id,
        category=ViolationCategory.OTHER,
        description="Báo cáo đã xử lý quá 180 ngày trước.",
        status=ViolationReportStatus.RESOLVED,
        resolution="Vi phạm cũ.",
        handled_by=admin.user_id,
        created_at=now - timedelta(days=186),
        updated_at=now - timedelta(days=185),
        resolved_at=now - timedelta(days=185),
    )
    r1 = ViolationReport(
        id=uuid4(),
        reporter_id=parent.user_id,
        reported_user_id=tutor.user_id,
        application_id=app1.id,
        category=ViolationCategory.FRAUD,
        description="Báo cáo gửi lúc 08:00 cần Admin xem xét sớm.",
        status=ViolationReportStatus.SUBMITTED,
        created_at=now - timedelta(hours=2),
        updated_at=now - timedelta(hours=2),
    )
    r2 = ViolationReport(
        id=uuid4(),
        reporter_id=other_parent.user_id,
        reported_user_id=tutor.user_id,
        application_id=app2.id,
        category=ViolationCategory.PAYMENT,
        description="Báo cáo gửi lúc 09:00 có hội thoại và minh chứng.",
        status=ViolationReportStatus.SUBMITTED,
        created_at=now - timedelta(hours=1),
        updated_at=now - timedelta(hours=1),
    )
    r_need = ViolationReport(
        id=uuid4(),
        reporter_id=parent.user_id,
        reported_user_id=tutor.user_id,
        application_id=app_need.id,
        category=ViolationCategory.OTHER,
        description="Báo cáo đang chờ bổ sung không có hội thoại.",
        status=ViolationReportStatus.NEED_MORE_EVIDENCE,
        evidence_request="Cần bổ sung ảnh.",
        handled_by=admin.user_id,
        created_at=now - timedelta(hours=3),
        updated_at=now - timedelta(minutes=10),
    )
    ev_path = f"violation-reports/{r2.id}/evidence.jpg"
    storage.upload(ev_path, JPEG_BYTES, "image/jpeg")
    ev = ViolationEvidence(
        id=uuid4(),
        report_id=r2.id,
        file_ref=ev_path,
        file_name="bang-chung.jpg",
        created_at=now,
    )
    conv = Conversation(id=uuid4(), application_id=app2.id, created_at=now - timedelta(hours=2))
    msgs = [
        Message(
            id=uuid4(),
            conversation_id=conv.id,
            sender_id=other_parent.user_id if idx % 2 == 0 else tutor.user_id,
            content=f"Tin nhắn thứ {idx + 1}",
            sent_at=now - timedelta(minutes=30 - idx * 5),
        )
        for idx in range(3)
    ]
    db_session.add_all([r_old, r_too_old, r1, r2, r_need, ev, conv, *msgs])
    db_session.commit()

    # Danh sách mặc định: Submitted, gửi sớm nhất trước (R1 trước R2).
    listing = await client.get("/api/violation-reports", headers=admin.headers)
    assert listing.status_code == 200
    items = listing.json()["data"]["items"]
    assert [item["id"] for item in items] == [str(r1.id), str(r2.id)]

    # Lọc category và status không hợp lệ -> 400.
    filtered = await client.get(
        "/api/violation-reports?status=NeedMoreEvidence&category=Other",
        headers=admin.headers,
    )
    assert filtered.status_code == 200
    assert [item["id"] for item in filtered.json()["data"]["items"]] == [str(r_need.id)]

    bad_filter = await client.get(
        "/api/violation-reports?status=Unknown&category=Spam",
        headers=admin.headers,
    )
    assert bad_filter.status_code == 400
    assert len(bad_filter.json()["errors"]) == 2

    # Chi tiết R2 cho Admin.
    detail = await client.get(f"/api/violation-reports/{r2.id}", headers=admin.headers)
    assert detail.status_code == 200
    data = detail.json()["data"]
    assert data["reporter"]["email"]
    assert data["reporter"]["phone"]
    assert data["reportedUser"]["email"]
    assert data["reportedUser"]["phone"]
    assert data["evidences"][0]["url"] == (f"https://storage.test/{ev_path}?expiresIn=3600")
    assert data["history"]["resolvedCountLast6Months"] == 1
    assert data["suggestedSanction"] == SanctionType.WARNING
    assert len(data["history"]["otherReports"]) == 4

    # Tin nhắn hội thoại của R2 và báo cáo không có hội thoại.
    msg_resp = await client.get(f"/api/violation-reports/{r2.id}/messages", headers=admin.headers)
    assert msg_resp.status_code == 200
    msg_items = msg_resp.json()["data"]["items"]
    assert [m["content"] for m in msg_items] == [
        "Tin nhắn thứ 1",
        "Tin nhắn thứ 2",
        "Tin nhắn thứ 3",
    ]
    assert msg_items[0]["senderName"] == "Trần Phụ Huynh 2"
    assert msg_items[1]["senderName"] == "Lê Gia Sư"

    empty_msgs = await client.get(
        f"/api/violation-reports/{r_need.id}/messages", headers=admin.headers
    )
    assert empty_msgs.status_code == 200
    assert empty_msgs.json()["data"] == {"items": [], "hasMore": False}

    missing_msgs = await client.get(
        f"/api/violation-reports/{uuid4()}/messages", headers=admin.headers
    )
    assert missing_msgs.status_code == 404


async def test_admin_yeu_cau_bo_sung_va_bac_bao_cao(  # AC-VIOLATION-07
    client: AsyncClient, db_session: Session, make_account, subjects
) -> None:
    admin = make_account(1)
    tutor = make_account(2)
    parent = make_account(3)

    app1 = _seed_application(
        db_session, tutor_id=tutor.user_id, parent_id=parent.user_id, subject_id=subjects[0].id
    )
    app2 = _seed_application(
        db_session, tutor_id=tutor.user_id, parent_id=parent.user_id, subject_id=subjects[1].id
    )
    created1 = await client.post(
        "/api/violation-reports",
        data={
            "applicationId": str(app1.id),
            "category": ViolationCategory.NO_SHOW,
            "description": "Gia sư không đến buổi dạy thử đã hẹn.",
        },
        headers=parent.headers,
    )
    created2 = await client.post(
        "/api/violation-reports",
        data={
            "applicationId": str(app2.id),
            "category": ViolationCategory.OTHER,
            "description": "Phản ánh chưa kèm chứng cứ cụ thể.",
        },
        headers=parent.headers,
    )
    r1_id = UUID(created1.json()["data"]["id"])
    r2_id = UUID(created2.json()["data"]["id"])

    # Yêu cầu bổ sung thiếu lời nhắn -> 400.
    bad_req = await client.post(
        f"/api/violation-reports/{r1_id}/request-evidence",
        json={"message": "   "},
        headers=admin.headers,
    )
    assert bad_req.status_code == 400

    # Yêu cầu bổ sung hợp lệ -> 200, NeedMoreEvidence, thông báo người báo cáo.
    ok_req = await client.post(
        f"/api/violation-reports/{r1_id}/request-evidence",
        json={"message": "Cần ảnh chụp tin nhắn hẹn buổi học."},
        headers=admin.headers,
    )
    assert ok_req.status_code == 200
    assert ok_req.json()["data"]["status"] == ViolationReportStatus.NEED_MORE_EVIDENCE

    reporter_detail = await client.get(f"/api/violation-reports/{r1_id}", headers=parent.headers)
    assert reporter_detail.status_code == 200
    assert (
        reporter_detail.json()["data"]["evidenceRequest"] == "Cần ảnh chụp tin nhắn hẹn buổi học."
    )

    # Bác bỏ R2 -> 200, chỉ người báo cáo nhận thông báo.
    bad_dismiss = await client.post(
        f"/api/violation-reports/{r2_id}/dismiss",
        json={},
        headers=admin.headers,
    )
    assert bad_dismiss.status_code == 400

    ok_dismiss = await client.post(
        f"/api/violation-reports/{r2_id}/dismiss",
        json={"reason": "Không đủ căn cứ."},
        headers=admin.headers,
    )
    assert ok_dismiss.status_code == 200
    assert ok_dismiss.json()["data"]["status"] == ViolationReportStatus.DISMISSED

    # Bác bỏ R1 đang NeedMoreEvidence -> 409.
    conflict_dismiss = await client.post(
        f"/api/violation-reports/{r1_id}/dismiss",
        json={"reason": "Thử bác khi không ở Submitted."},
        headers=admin.headers,
    )
    assert conflict_dismiss.status_code == 409

    parent_notis = db_session.scalars(
        select(Notification).where(
            Notification.recipient_id == parent.user_id,
            Notification.type == NotificationType.VIOLATION,
        )
    ).all()
    assert len(parent_notis) == 2
    assert (
        db_session.query(Notification)
        .filter(
            Notification.recipient_id == tutor.user_id,
            Notification.type == NotificationType.VIOLATION,
        )
        .count()
        == 0
    )
    logs_r1 = db_session.scalars(
        select(AuditLog)
        .where(AuditLog.entity == "ViolationReport", AuditLog.entity_id == r1_id)
        .order_by(AuditLog.created_at.asc())
    ).all()
    assert [(log.from_status, log.to_status) for log in logs_r1] == [
        (None, ViolationReportStatus.SUBMITTED),
        (ViolationReportStatus.SUBMITTED, ViolationReportStatus.NEED_MORE_EVIDENCE),
    ]


@pytest.mark.parametrize("lock_days", [30, 90])
async def test_admin_ket_luan_che_tai_dung_bac(  # AC-VIOLATION-08, D23
    client: AsyncClient, db_session: Session, make_account, subjects, lock_days
) -> None:
    admin = make_account(1)
    tutor = make_account(2)
    other_tutor = make_account(2)
    parent = make_account(3)

    report_ids: list[UUID] = []
    for idx in range(3):
        app = _seed_application(
            db_session,
            tutor_id=tutor.user_id,
            parent_id=parent.user_id,
            subject_id=subjects[idx].id,
        )
        resp = await client.post(
            "/api/violation-reports",
            data={
                "applicationId": str(app.id),
                "category": ViolationCategory.NO_SHOW,
                "description": f"Vi phạm lần {idx + 1} bỏ buổi học không báo trước.",
            },
            headers=parent.headers,
        )
        assert resp.status_code == 201
        report_ids.append(UUID(resp.json()["data"]["id"]))

    # Lần 1: Warning -> 400, None -> 200 không tạo dòng account_sanctions.
    r1_wrong = await client.post(
        f"/api/violation-reports/{report_ids[0]}/resolve",
        json={"resolution": "Xác nhận bỏ buổi lần 1.", "sanctionType": SanctionType.WARNING},
        headers=admin.headers,
    )
    assert r1_wrong.status_code == 400
    assert r1_wrong.json()["message"] == "Chế tài không đúng bậc theo số vi phạm."

    r1_ok = await client.post(
        f"/api/violation-reports/{report_ids[0]}/resolve",
        json={"resolution": "Ghi nhận vi phạm lần 1.", "sanctionType": SanctionType.NONE},
        headers=admin.headers,
    )
    assert r1_ok.status_code == 200
    assert r1_ok.json()["data"]["sanction"] is None
    assert db_session.query(AccountSanction).count() == 0

    # Lần 2: None -> 400, Warning -> 200 tạo Warning.
    r2_wrong = await client.post(
        f"/api/violation-reports/{report_ids[1]}/resolve",
        json={"resolution": "Xử lý lần 2.", "sanctionType": SanctionType.NONE},
        headers=admin.headers,
    )
    assert r2_wrong.status_code == 400

    r2_ok = await client.post(
        f"/api/violation-reports/{report_ids[1]}/resolve",
        json={"resolution": "Cảnh cáo vi phạm lần 2.", "sanctionType": SanctionType.WARNING},
        headers=admin.headers,
    )
    assert r2_ok.status_code == 200
    assert r2_ok.json()["data"]["sanction"]["type"] == SanctionType.WARNING
    assert r2_ok.json()["data"]["sanction"]["lockedUntilUtc"] is None

    r2_admin_detail = await client.get(
        f"/api/violation-reports/{report_ids[1]}", headers=admin.headers
    )
    assert r2_admin_detail.status_code == 200
    assert r2_admin_detail.json()["data"]["suggestedSanction"] == SanctionType.WARNING

    # Lần 3: FeatureLock thiếu lockDays / sai biên -> 400, hai biên 30 và 90 -> 200.
    for bad_payload in (
        {"resolution": "Lần 3", "sanctionType": SanctionType.FEATURE_LOCK},
        {"resolution": "Lần 3", "sanctionType": SanctionType.FEATURE_LOCK, "lockDays": 29},
        {"resolution": "Lần 3", "sanctionType": SanctionType.FEATURE_LOCK, "lockDays": 91},
        {"resolution": "Lần 3", "sanctionType": SanctionType.WARNING, "lockDays": 30},
    ):
        bad_r3 = await client.post(
            f"/api/violation-reports/{report_ids[2]}/resolve",
            json=bad_payload,
            headers=admin.headers,
        )
        assert bad_r3.status_code == 400

    r3_ok = await client.post(
        f"/api/violation-reports/{report_ids[2]}/resolve",
        json={
            "resolution": f"Khóa tính năng {lock_days} ngày do tái phạm lần 3.",
            "sanctionType": SanctionType.FEATURE_LOCK,
            "lockDays": lock_days,
        },
        headers=admin.headers,
    )
    assert r3_ok.status_code == 200
    r3_data = r3_ok.json()["data"]
    assert r3_data["sanction"]["type"] == SanctionType.FEATURE_LOCK
    locked_until = datetime.fromisoformat(r3_data["sanction"]["lockedUntilUtc"])
    resolved_at = datetime.fromisoformat(r3_data["resolvedAtUtc"])
    assert locked_until - resolved_at == timedelta(days=lock_days)

    # Hai bên đều nhận thông báo Violation cho cả 3 lần kết luận.
    assert (
        db_session.query(Notification)
        .filter(
            Notification.recipient_id == tutor.user_id,
            Notification.type == NotificationType.VIOLATION,
        )
        .count()
        == 3
    )
    assert (
        db_session.query(Notification)
        .filter(
            Notification.recipient_id == parent.user_id,
            Notification.type == NotificationType.VIOLATION,
        )
        .count()
        == 3
    )

    # Người báo cáo không thấy loại chế tài cụ thể ở detail.
    reporter_detail = await client.get(
        f"/api/violation-reports/{report_ids[2]}", headers=parent.headers
    )
    assert reporter_detail.status_code == 200
    assert "sanction" not in reporter_detail.json()["data"]

    # Vi phạm nghiêm trọng lần đầu vẫn chọn được PermanentBan -> is_active = False.
    serious_app = _seed_application(
        db_session,
        tutor_id=other_tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[3].id,
    )
    serious_resp = await client.post(
        "/api/violation-reports",
        data={
            "applicationId": str(serious_app.id),
            "category": ViolationCategory.FRAUD,
            "description": "Gia sư có hành vi lừa đảo nghiêm trọng.",
        },
        headers=parent.headers,
    )
    serious_id = UUID(serious_resp.json()["data"]["id"])
    ban_resp = await client.post(
        f"/api/violation-reports/{serious_id}/resolve",
        json={
            "resolution": "Khóa vĩnh viễn do lừa đảo nghiêm trọng.",
            "sanctionType": SanctionType.PERMANENT_BAN,
        },
        headers=admin.headers,
    )
    assert ban_resp.status_code == 200
    assert ban_resp.json()["data"]["sanction"]["type"] == SanctionType.PERMANENT_BAN
    db_session.expire_all()
    banned_user = db_session.get(User, other_tutor.user_id)
    assert banned_user is not None and banned_user.is_active is False


async def test_hieu_luc_khoa_tinh_nang_va_khoa_vinh_vien(  # AC-VIOLATION-09
    client: AsyncClient, db_session: Session, make_account, subjects
) -> None:
    admin = make_account(1)
    tutor = make_account(2)
    parent = make_account(3)
    banned_parent = make_account(3)

    now = datetime.now(timezone.utc)
    # Seed dữ liệu nền cho ứng tuyển, chat, đăng tin.
    app_chat = _seed_application(
        db_session,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        subject_id=subjects[0].id,
        status="TrialInvited",
    )
    conv = Conversation(id=uuid4(), application_id=app_chat.id, created_at=now)
    student = Student(
        id=uuid4(),
        parent_id=parent.user_id,
        full_name="Học sinh An",
        grade_level=10,
        created_at=now,
    )
    tutor_profile = TutorProfile(
        id=uuid4(),
        tutor_id=tutor.user_id,
        title="Hồ sơ Toán đã duyệt",
        description="Kinh nghiệm 2 năm.",
        education_level="UpperSecondary",
        teaching_mode="Online",
        province="Hà Nội",
        teaching_wards=[],
        expected_fee_per_session=200_000,
        status="Approved",
        availability="Accepting",
        is_default=True,
        created_at=now,
        updated_at=now,
    )
    open_req = TutorRequest(
        id=uuid4(),
        parent_id=parent.user_id,
        student_id=student.id,
        subject_id=subjects[1].id,
        title="Tìm gia sư Lý",
        education_level="UpperSecondary",
        teaching_mode="Online",
        sessions_per_week=2,
        min_fee=150_000,
        max_fee=250_000,
        requirements="Dạy chắc kiến thức.",
        status="Recruiting",
        submitted_at=now,
        created_at=now,
        updated_at=now,
    )
    report_tutor = ViolationReport(
        id=uuid4(),
        reporter_id=parent.user_id,
        reported_user_id=tutor.user_id,
        application_id=app_chat.id,
        category=ViolationCategory.NO_SHOW,
        description="Báo cáo dùng để gắn chế tài khóa tính năng gia sư.",
        status=ViolationReportStatus.RESOLVED,
        resolution="Khóa tính năng gia sư.",
        handled_by=admin.user_id,
        created_at=now - timedelta(days=1),
        updated_at=now,
        resolved_at=now,
    )
    report_parent = ViolationReport(
        id=uuid4(),
        reporter_id=tutor.user_id,
        reported_user_id=parent.user_id,
        application_id=app_chat.id,
        category=ViolationCategory.PAYMENT,
        description="Báo cáo dùng để gắn chế tài khóa tính năng phụ huynh.",
        status=ViolationReportStatus.RESOLVED,
        resolution="Khóa tính năng phụ huynh.",
        handled_by=admin.user_id,
        created_at=now - timedelta(days=1),
        updated_at=now,
        resolved_at=now,
    )
    tutor_lock_until = now + timedelta(days=30)
    parent_lock_until = now + timedelta(days=45)
    sanction_tutor = AccountSanction(
        id=uuid4(),
        user_id=tutor.user_id,
        report_id=report_tutor.id,
        type=SanctionType.FEATURE_LOCK,
        locked_until=tutor_lock_until,
        reason="Khóa tính năng ứng tuyển.",
        created_by=admin.user_id,
        created_at=now,
    )
    sanction_parent = AccountSanction(
        id=uuid4(),
        user_id=parent.user_id,
        report_id=report_parent.id,
        type=SanctionType.FEATURE_LOCK,
        locked_until=parent_lock_until,
        reason="Khóa tính năng đăng tin.",
        created_by=admin.user_id,
        created_at=now,
    )
    banned_user = db_session.get(User, banned_parent.user_id)
    assert banned_user is not None
    banned_user.is_active = False
    db_session.add_all(
        [
            conv,
            student,
            tutor_profile,
            open_req,
            report_tutor,
            report_parent,
            sanction_tutor,
            sanction_parent,
        ]
    )
    db_session.commit()

    # Gia sư bị FeatureLock: ứng tuyển -> 403 kèm ngày hết khóa; chat -> 201.
    apply_resp = await client.post(
        "/api/tutor-applications",
        json={
            "requestId": str(open_req.id),
            "profileId": str(tutor_profile.id),
            "introduction": "Em có thể dạy tốt môn Vật lý lớp 10.",
        },
        headers=tutor.headers,
    )
    assert apply_resp.status_code == 403
    assert apply_resp.json()["message"] == (
        f"Tài khoản bị khóa tính năng đến {tutor_lock_until:%d/%m/%Y}."
    )

    chat_resp = await client.post(
        f"/api/conversations/{conv.id}/messages",
        json={"content": "Em vẫn trao đổi được trong hội thoại đang mở."},
        headers=tutor.headers,
    )
    assert chat_resp.status_code == 201

    # Phụ huynh bị FeatureLock: tạo tin mới -> 403; sửa tin đang có -> 200.
    create_req_resp = await client.post(
        "/api/tutor-requests",
        json={
            "studentId": str(student.id),
            "subjectId": subjects[2].id,
            "educationLevel": "UpperSecondary",
            "teachingMode": "Online",
            "sessionsPerWeek": 2,
            "minFee": 150_000,
            "maxFee": 250_000,
            "requirements": "Cần gia sư có kinh nghiệm.",
        },
        headers=parent.headers,
    )
    assert create_req_resp.status_code == 403
    assert create_req_resp.json()["message"] == (
        f"Tài khoản bị khóa tính năng đến {parent_lock_until:%d/%m/%Y}."
    )

    update_req_resp = await client.put(
        f"/api/tutor-requests/{open_req.id}",
        json={
            "studentId": str(student.id),
            "subjectId": subjects[1].id,
            "educationLevel": "UpperSecondary",
            "teachingMode": "Online",
            "sessionsPerWeek": 3,
            "minFee": 150_000,
            "maxFee": 250_000,
            "requirements": "Cập nhật số buổi học.",
        },
        headers=parent.headers,
    )
    assert update_req_resp.status_code == 200

    # Hết hạn FeatureLock -> thao tác trở lại bình thường (khôi phục tin về Recruiting sau khi sửa).
    open_req.status = "Recruiting"
    sanction_tutor.locked_until = now - timedelta(seconds=1)
    sanction_parent.locked_until = now - timedelta(seconds=1)
    db_session.commit()

    apply_ok = await client.post(
        "/api/tutor-applications",
        json={
            "requestId": str(open_req.id),
            "profileId": str(tutor_profile.id),
            "introduction": "Em có thể dạy tốt môn Vật lý lớp 10.",
        },
        headers=tutor.headers,
    )
    assert apply_ok.status_code == 201

    create_ok = await client.post(
        "/api/tutor-requests",
        json={
            "studentId": str(student.id),
            "subjectId": subjects[2].id,
            "educationLevel": "UpperSecondary",
            "teachingMode": "Online",
            "sessionsPerWeek": 2,
            "minFee": 150_000,
            "maxFee": 250_000,
            "requirements": "Cần gia sư có kinh nghiệm.",
        },
        headers=parent.headers,
    )
    assert create_ok.status_code == 201

    # Phụ huynh bị PermanentBan -> 401.
    me_banned = await client.get("/api/auth/me", headers=banned_parent.headers)
    assert me_banned.status_code == 401


async def test_chi_admin_duoc_xu_ly_va_chi_xu_ly_mot_lan(  # AC-VIOLATION-10
    client: AsyncClient, db_session: Session, make_account, subjects, storage
) -> None:
    admin1 = make_account(1)
    tutor = make_account(2)
    parent = make_account(3)

    app_record = _seed_application(
        db_session, tutor_id=tutor.user_id, parent_id=parent.user_id, subject_id=subjects[0].id
    )
    created = await client.post(
        "/api/violation-reports",
        data={
            "applicationId": str(app_record.id),
            "category": ViolationCategory.HARASSMENT,
            "description": "Báo cáo để kiểm tra phân quyền và xử lý một lần.",
        },
        headers=parent.headers,
    )
    report_id = UUID(created.json()["data"]["id"])

    for account in (tutor, parent):
        assert (
            await client.get("/api/violation-reports", headers=account.headers)
        ).status_code == 403
        assert (
            await client.get(
                f"/api/violation-reports/{report_id}/messages", headers=account.headers
            )
        ).status_code == 403
        assert (
            await client.post(
                f"/api/violation-reports/{report_id}/request-evidence",
                json={"message": "Thử gọi không đúng quyền."},
                headers=account.headers,
            )
        ).status_code == 403
        assert (
            await client.post(
                f"/api/violation-reports/{report_id}/dismiss",
                json={"reason": "Thử gọi không đúng quyền."},
                headers=account.headers,
            )
        ).status_code == 403
        assert (
            await client.post(
                f"/api/violation-reports/{report_id}/resolve",
                json={"resolution": "Thử gọi không đúng quyền.", "sanctionType": SanctionType.NONE},
                headers=account.headers,
            )
        ).status_code == 403

    bind = db_session.get_bind()
    if bind.dialect.name != "postgresql":
        # Trên SQLite kiểm tra tuần tự xử lý lần 2 bị 409; test đồng thời chạy trên PostgreSQL.
        ok = await client.post(
            f"/api/violation-reports/{report_id}/dismiss",
            json={"reason": "Không đủ bằng chứng."},
            headers=admin1.headers,
        )
        assert ok.status_code == 200
        dup = await client.post(
            f"/api/violation-reports/{report_id}/resolve",
            json={"resolution": "Xử lý trùng.", "sanctionType": SanctionType.NONE},
            headers=admin1.headers,
        )
        assert dup.status_code == 409
        logs = db_session.scalars(
            select(AuditLog).where(
                AuditLog.entity == "ViolationReport",
                AuditLog.entity_id == report_id,
                AuditLog.from_status == ViolationReportStatus.SUBMITTED,
            )
        ).all()
        assert len(logs) == 1
        return

    admin2 = make_account(1)
    from sqlalchemy.orm import sessionmaker

    factory = sessionmaker(bind=bind, autoflush=False, expire_on_commit=False)
    barrier = Barrier(2)

    def run_dismiss() -> str:
        with factory() as session:
            service = ViolationReportService(
                ViolationReportRepository(session),
                storage,
                NotificationService(NotificationRepository(session), LoggingEmailSender()),
                AuditLogService(AuditLogRepository(session)),
            )
            barrier.wait(timeout=5)
            try:
                service.dismiss(
                    admin1.user_id, report_id, DismissViolationBody(reason="Bác đồng thời.")
                )
                return "ok"
            except ConflictError:
                return "conflict"

    def run_resolve() -> str:
        with factory() as session:
            service = ViolationReportService(
                ViolationReportRepository(session),
                storage,
                NotificationService(NotificationRepository(session), LoggingEmailSender()),
                AuditLogService(AuditLogRepository(session)),
            )
            barrier.wait(timeout=5)
            try:
                service.resolve(
                    admin2.user_id,
                    report_id,
                    ResolveViolationBody(
                        resolution="Kết luận đồng thời.", sanctionType=SanctionType.NONE
                    ),
                )
                return "ok"
            except ConflictError:
                return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run_dismiss), pool.submit(run_resolve)]
        outcomes = sorted(future.result(timeout=10) for future in futures)

    assert outcomes == ["conflict", "ok"]
    with factory() as check_session:
        logs = check_session.scalars(
            select(AuditLog).where(
                AuditLog.entity == "ViolationReport",
                AuditLog.entity_id == report_id,
                AuditLog.from_status == ViolationReportStatus.SUBMITTED,
            )
        ).all()
        assert len(logs) == 1


async def test_d23_ranh_gioi_180_ngay_chi_dem_bao_cao_da_ket_luan(
    db_session: Session, make_account, subjects
) -> None:
    admin, tutor, parent = make_account(1), make_account(2), make_account(3)
    now = datetime(2026, 12, 6, 12, tzinfo=timezone.utc)
    cutoff = now - timedelta(days=180)
    reports = []
    for index, (status, resolved_at) in enumerate(
        (
            (ViolationReportStatus.RESOLVED, cutoff - timedelta(microseconds=1)),
            (ViolationReportStatus.RESOLVED, cutoff),
            (ViolationReportStatus.RESOLVED, cutoff + timedelta(microseconds=1)),
            (ViolationReportStatus.SUBMITTED, None),
        )
    ):
        application = _seed_application(
            db_session,
            tutor_id=tutor.user_id,
            parent_id=parent.user_id,
            subject_id=subjects[index].id,
        )
        report = ViolationReport(
            id=uuid4(),
            reporter_id=parent.user_id,
            reported_user_id=tutor.user_id,
            application_id=application.id,
            category=ViolationCategory.NO_SHOW,
            description="[TEST] Kiểm tra ranh giới thời hạn.",
            status=status,
            resolution="Đã kết luận" if resolved_at else None,
            handled_by=admin.user_id if resolved_at else None,
            created_at=cutoff - timedelta(days=1),
            updated_at=resolved_at or now,
            resolved_at=resolved_at,
        )
        reports.append(report)
        db_session.add(report)
        db_session.commit()
    repository = ViolationReportRepository(db_session)
    assert repository.count_resolved_since(tutor.user_id, cutoff) == 2
    assert (
        repository.count_resolved_since(tutor.user_id, cutoff, exclude_report_id=reports[1].id) == 1
    )
