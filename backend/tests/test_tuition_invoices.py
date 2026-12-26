from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import VIETNAM_TIMEZONE
from app.core.constants import NotificationType
from app.core.email_sender import LoggingEmailSender
from app.db.models import (
    AuditLog,
    ClassSession,
    LearningRoadmap,
    Notification,
    Payment,
    TuitionInvoice,
)
from app.repositories.audit_logs import AuditLogRepository
from app.repositories.notifications import NotificationRepository
from app.repositories.tuition_invoices import TuitionInvoiceRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.tuition_invoices import CreatePaymentRequest
from app.services.audit_logs import AuditLogService
from app.services.errors import ConflictError
from app.services.notifications import NotificationService
from app.services.tuition_billing import TuitionBillingService
from app.services.tuition_invoices import TuitionInvoiceService
from app.worker.jobs import build_default_jobs
from app.worker.runner import run_due_jobs
from tests.test_learning_roadmaps import relation as relation
from tests.test_tutor_recruitment import profile_factory as profile_factory
from tests.test_tutor_recruitment import requests_factory as requests_factory

pytestmark = pytest.mark.anyio
TUITION = "/api/tuition-invoices"
# 09:00 ngày 01/12/2026 giờ Việt Nam = 02:00 UTC
BILLING_NOW = datetime(2026, 12, 1, 2, 0, tzinfo=timezone.utc)


def expect(response, status: int = 200) -> dict:
    assert response.status_code == status, response.text
    return response.json()["data"]


def _seed_roadmap(
    db_session: Session,
    *,
    tutor,
    parent,
    application,
    status: str = "Active",
    fee_per_session: int = 200_000,
) -> LearningRoadmap:
    now = datetime(2026, 10, 20, 10, 0, tzinfo=timezone.utc)
    roadmap = LearningRoadmap(
        id=uuid4(),
        application_id=application.id,
        tutor_id=tutor.user_id,
        parent_id=parent.user_id,
        student_id=application.request.student_id,
        subject_id=application.request.subject_id,
        goal="Ôn tập Toán lớp 11 theo từng tuần.",
        schedule_slots=[{"dayOfWeek": 2, "startTime": "19:00", "endTime": "20:30"}],
        schedule_note=None,
        fee_per_session=fee_per_session,
        start_date=date(2026, 10, 25),
        end_date=None,
        status=status,
        created_at=now,
        updated_at=now,
    )
    db_session.add(roadmap)
    db_session.commit()
    return roadmap


def _add_session(
    db_session: Session,
    roadmap_id: UUID,
    *,
    start_utc: datetime,
    status: str = "Completed",
    taught_content: str = "Ôn tập phương trình bậc hai.",
) -> ClassSession:
    end_utc = start_utc + timedelta(minutes=90)
    confirmed_at = end_utc + timedelta(hours=1) if status == "Completed" else None
    session = ClassSession(
        id=uuid4(),
        roadmap_id=roadmap_id,
        scheduled_start_at=start_utc,
        scheduled_end_at=end_utc,
        status=status,
        taught_content=taught_content if status != "Scheduled" else None,
        homework="Làm 5 bài tập.",
        understanding_level=4 if status != "Scheduled" else None,
        tutor_note="Nắm chắc kiến thức.",
        recorded_at=end_utc if status != "Scheduled" else None,
        confirmed_at=confirmed_at,
        created_at=start_utc - timedelta(days=1),
        updated_at=confirmed_at or end_utc,
    )
    db_session.add(session)
    db_session.commit()
    return session


async def test_ac_tuition_01_tong_hop_ky_hoc_phi_theo_gio_viet_nam(  # AC-TUITION-01, FR-24, BR-17
    client, db_session: Session, relation, monkeypatch: pytest.MonkeyPatch
) -> None:
    parent, tutor, add_application = relation
    l1 = _seed_roadmap(
        db_session,
        tutor=tutor,
        parent=parent,
        application=add_application(),
        fee_per_session=200_000,
    )
    l2 = _seed_roadmap(
        db_session,
        tutor=tutor,
        parent=parent,
        application=add_application(),
        status="Ended",
        fee_per_session=150_000,
    )
    l3 = _seed_roadmap(
        db_session,
        tutor=tutor,
        parent=parent,
        application=add_application(),
        fee_per_session=200_000,
    )

    # L1: 5 buổi Completed trong tháng 11/2026 giờ VN (gồm 00:00 ngày 01/11 và 23:30 ngày 30/11).
    nov_starts = [
        datetime(2026, 10, 31, 17, 0, tzinfo=timezone.utc),  # 01/11 00:00 VN
        datetime(2026, 11, 5, 12, 0, tzinfo=timezone.utc),
        datetime(2026, 11, 12, 12, 0, tzinfo=timezone.utc),
        datetime(2026, 11, 19, 12, 0, tzinfo=timezone.utc),
        datetime(2026, 11, 30, 16, 30, tzinfo=timezone.utc),  # 30/11 23:30 VN
    ]
    for index, start in enumerate(nov_starts, start=1):
        _add_session(db_session, l1.id, start_utc=start, taught_content=f"Bài giảng số {index}.")

    # Không được tính: PendingConfirm, Cancelled trong tháng 11 và buổi thuộc tháng 12 giờ VN.
    _add_session(
        db_session,
        l1.id,
        start_utc=datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc),
        status="PendingConfirm",
    )
    _add_session(
        db_session,
        l1.id,
        start_utc=datetime(2026, 11, 22, 12, 0, tzinfo=timezone.utc),
        status="Cancelled",
    )
    _add_session(
        db_session,
        l1.id,
        start_utc=datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc),
        status="Completed",
    )
    _add_session(
        db_session,
        l1.id,
        start_utc=datetime(2026, 11, 30, 17, 30, tzinfo=timezone.utc),
        status="Completed",
    )  # 01/12 00:30 VN

    # L2 (Ended): 2 buổi Completed trong tháng 11/2026 giờ VN.
    _add_session(db_session, l2.id, start_utc=datetime(2026, 11, 3, 12, 0, tzinfo=timezone.utc))
    _add_session(db_session, l2.id, start_utc=datetime(2026, 11, 10, 12, 0, tzinfo=timezone.utc))

    # L3: không có buổi Completed nào trong tháng 11/2026.
    _add_session(
        db_session,
        l3.id,
        start_utc=datetime(2026, 11, 14, 12, 0, tzinfo=timezone.utc),
        status="PendingConfirm",
    )

    monkeypatch.setattr("app.services.tuition_billing.utc_now", lambda: BILLING_NOW)
    sent_emails: list[tuple[UUID, str]] = []

    class CaptureEmailSender:
        def send(
            self,
            *,
            recipient_id: UUID,
            recipient_email: str,
            notification_type: str,
            title: str,
            message: str,
            link: str | None = None,
        ) -> None:
            del recipient_email, title, message, link
            sent_emails.append((recipient_id, notification_type))

    disable_tutor_email = await client.put(
        "/api/notification-preferences",
        headers=tutor.headers,
        json={"items": [{"type": NotificationType.TUITION, "emailEnabled": False}]},
    )
    assert disable_tutor_email.status_code == 200

    session_factory = sessionmaker(bind=db_session.bind, autoflush=False, expire_on_commit=False)
    tuition_jobs = [job for job in build_default_jobs() if job.name == "tuition-monthly-invoice"]
    assert len(tuition_jobs) == 1
    results = run_due_jobs(
        tuition_jobs,
        last_runs={},
        now_monotonic=100.0,
        session_factory=session_factory,
        email_sender=CaptureEmailSender(),
    )
    assert {r.name: r.processed for r in results} == {"tuition-monthly-invoice": 2}
    assert all(r.succeeded for r in results)

    invoices = list(
        db_session.scalars(select(TuitionInvoice).order_by(TuitionInvoice.amount.desc()))
    )
    assert len(invoices) == 2
    inv1, inv2 = invoices[0], invoices[1]
    assert (
        inv1.roadmap_id,
        inv1.period_month,
        inv1.session_count,
        inv1.amount,
        inv1.due_date,
        inv1.status,
    ) == (
        l1.id,
        date(2026, 11, 1),
        5,
        1_000_000,
        date(2026, 12, 7),
        "Unpaid",
    )
    assert (
        inv2.roadmap_id,
        inv2.period_month,
        inv2.session_count,
        inv2.amount,
        inv2.due_date,
        inv2.status,
    ) == (
        l2.id,
        date(2026, 11, 1),
        2,
        300_000,
        date(2026, 12, 7),
        "Unpaid",
    )

    notifications = list(
        db_session.scalars(
            select(Notification).where(Notification.type == NotificationType.TUITION)
        )
    )
    assert len(notifications) == 4
    assert {n.link for n in notifications} == {"/parent/payments", "/tutor/tuition"}
    tutor_messages = [n.message for n in notifications if n.recipient_id == tutor.user_id]
    assert tutor_messages and all(
        "Học sinh Kiểm thử" not in message and "lớp " in message and "phụ huynh " in message
        for message in tutor_messages
    )
    # Tắt email phía gia sư vẫn tạo thông báo trong ứng dụng, chỉ gửi email cho phụ huynh.
    assert sent_emails == [
        (parent.user_id, NotificationType.TUITION),
        (parent.user_id, NotificationType.TUITION),
    ]
    assert (
        list(db_session.scalars(select(AuditLog).where(AuditLog.entity == "TuitionInvoice"))) == []
    )


async def test_tong_hop_qua_moc_nam_moi_va_theo_batch(  # FR-24, D15
    db_session: Session, relation, monkeypatch: pytest.MonkeyPatch
) -> None:
    parent, tutor, add_application = relation
    l1 = _seed_roadmap(db_session, tutor=tutor, parent=parent, application=add_application())
    l2 = _seed_roadmap(db_session, tutor=tutor, parent=parent, application=add_application())
    # Hai buổi Completed trong tháng 12/2026 giờ VN; tháng 01/2027 phải tạo kỳ 2026-12-01.
    _add_session(db_session, l1.id, start_utc=datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc))
    _add_session(db_session, l2.id, start_utc=datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc))

    jan_now = datetime(2027, 1, 1, 0, 10, tzinfo=timezone.utc)  # 01/01/2027 07:10 VN
    monkeypatch.setattr("app.services.tuition_billing.utc_now", lambda: jan_now)
    billing = TuitionBillingService(
        TuitionInvoiceRepository(db_session),
        NotificationService(NotificationRepository(db_session), LoggingEmailSender()),
    )
    assert billing.generate_monthly_invoices(batch_size=1) == 2

    invoices = list(db_session.scalars(select(TuitionInvoice)))
    assert len(invoices) == 2
    assert {(inv.period_month, inv.due_date) for inv in invoices} == {
        (date(2026, 12, 1), date(2027, 1, 7))
    }


async def test_worker_bao_loi_neu_khong_luu_duoc_ky_moi(db_session, relation, monkeypatch):
    parent, tutor, add = relation
    roadmap = _seed_roadmap(db_session, tutor=tutor, parent=parent, application=add())
    _add_session(db_session, roadmap.id, start_utc=BILLING_NOW - timedelta(days=3))
    monkeypatch.setattr("app.services.tuition_billing.utc_now", lambda: BILLING_NOW)
    repository = TuitionInvoiceRepository(db_session)
    billing = TuitionBillingService(
        repository, NotificationService(NotificationRepository(db_session), LoggingEmailSender())
    )

    def fail_insert(invoice):
        raise IntegrityError("insert", {}, ValueError("invalid invoice"))

    monkeypatch.setattr(repository, "add_invoice", fail_insert)
    with pytest.raises(IntegrityError):
        billing.generate_monthly_invoices()


async def test_ac_tuition_02_chong_trung_va_xem_danh_sach_chi_tiet(  # AC-TUITION-02, FR-24
    client, db_session: Session, relation, monkeypatch: pytest.MonkeyPatch
) -> None:
    parent, tutor, add_application = relation
    roadmap = _seed_roadmap(db_session, tutor=tutor, parent=parent, application=add_application())
    for i in range(5):
        _add_session(
            db_session,
            roadmap.id,
            start_utc=datetime(2026, 11, 2 + i * 3, 12, 0, tzinfo=timezone.utc),
            taught_content=f"Buổi học thứ {i + 1}.",
        )
    # Thêm 1 buổi thuộc tháng 10 để kiểm tra lọc buổi trong chi tiết và thứ tự periodMonth DESC.
    _add_session(
        db_session,
        roadmap.id,
        start_utc=datetime(2026, 10, 26, 12, 0, tzinfo=timezone.utc),
        taught_content="Buổi học tháng 10.",
    )
    old_invoice = TuitionInvoice(
        id=uuid4(),
        roadmap_id=roadmap.id,
        period_month=date(2026, 10, 1),
        session_count=1,
        amount=200_000,
        due_date=date(2026, 11, 7),
        status="Paid",
        created_at=datetime(2026, 11, 1, 2, 0, tzinfo=timezone.utc),
        updated_at=datetime(2026, 11, 2, 2, 0, tzinfo=timezone.utc),
    )
    db_session.add(old_invoice)
    db_session.commit()

    monkeypatch.setattr("app.services.tuition_billing.utc_now", lambda: BILLING_NOW)
    billing = TuitionBillingService(
        TuitionInvoiceRepository(db_session),
        NotificationService(NotificationRepository(db_session), LoggingEmailSender()),
    )
    assert billing.generate_monthly_invoices() == 1
    assert billing.generate_monthly_invoices() == 0

    all_invoices = list(db_session.scalars(select(TuitionInvoice)))
    assert len(all_invoices) == 2

    parent_page = expect(await client.get(f"{TUITION}/mine", headers=parent.headers))
    assert parent_page["totalCount"] == 2
    assert [item["periodMonth"] for item in parent_page["items"]] == ["2026-11-01", "2026-10-01"]
    first = parent_page["items"][0]
    assert first["sessionCount"] == 5
    assert first["feePerSession"] == 200_000
    assert first["amount"] == 1_000_000
    assert first["dueDate"] == "2026-12-07"
    assert first["status"] == "Unpaid"
    assert first["studentName"] == "Học sinh Kiểm thử"
    assert first["subjectName"] == "Toán"
    assert first["counterpart"] == {"fullName": "Nguyễn Văn Gia Sư"}
    assert first["payment"] is None

    page2 = expect(
        await client.get(
            f"{TUITION}/mine", headers=parent.headers, params={"page": 2, "pageSize": 1}
        )
    )
    assert page2["totalCount"] == 2
    assert [item["periodMonth"] for item in page2["items"]] == ["2026-10-01"]

    tutor_page = expect(
        await client.get(
            f"{TUITION}/mine",
            headers=tutor.headers,
            params={"status": "Unpaid", "roadmapId": str(roadmap.id), "page": 1, "pageSize": 10},
        )
    )
    assert tutor_page["totalCount"] == 1
    assert tutor_page["items"][0]["id"] == first["id"]
    assert tutor_page["items"][0]["studentName"] is None
    assert tutor_page["items"][0]["studentGradeLevel"] == first["studentGradeLevel"]
    tutor_detail = expect(await client.get(f"{TUITION}/{first['id']}", headers=tutor.headers))
    assert tutor_detail["studentName"] is None

    empty_filter = expect(
        await client.get(
            f"{TUITION}/mine",
            headers=parent.headers,
            params={"status": "", "roadmapId": ""},
        )
    )
    assert empty_filter["totalCount"] == 2

    bad_status = await client.get(
        f"{TUITION}/mine", headers=parent.headers, params={"status": "Unknown"}
    )
    assert bad_status.status_code == 400
    bad_roadmap = await client.get(
        f"{TUITION}/mine", headers=parent.headers, params={"roadmapId": "abc"}
    )
    assert bad_roadmap.status_code == 400

    detail = expect(await client.get(f"{TUITION}/{first['id']}", headers=parent.headers))
    assert len(detail["completedSessions"]) == 5
    starts = [s["scheduledStartAtUtc"] for s in detail["completedSessions"]]
    assert starts == sorted(starts)
    assert all(s["taughtContent"].startswith("Buổi học thứ ") for s in detail["completedSessions"])


async def test_ac_tuition_03_04_05_ghi_nhan_va_xac_nhan_thanh_toan(
    client, db_session: Session, relation
) -> None:  # AC-TUITION-03..05, FR-25, BR-18
    parent, tutor, add_application = relation
    r1 = _seed_roadmap(db_session, tutor=tutor, parent=parent, application=add_application())
    r2 = _seed_roadmap(db_session, tutor=tutor, parent=parent, application=add_application())
    now = datetime(2026, 12, 1, 2, 0, tzinfo=timezone.utc)
    i1 = TuitionInvoice(
        id=uuid4(),
        roadmap_id=r1.id,
        period_month=date(2026, 11, 1),
        session_count=5,
        amount=1_000_000,
        due_date=date(2026, 12, 7),
        status="Unpaid",
        created_at=now,
        updated_at=now,
    )
    i2 = TuitionInvoice(
        id=uuid4(),
        roadmap_id=r2.id,
        period_month=date(2026, 11, 1),
        session_count=3,
        amount=600_000,
        due_date=date(2026, 12, 7),
        status="Overdue",
        created_at=now,
        updated_at=now,
    )
    db_session.add_all([i1, i2])
    db_session.commit()

    # AC-TUITION-04(a, b): validation 400 và ca biên 100 / 101 ký tự.
    bad_method = await client.post(
        f"{TUITION}/{i1.id}/payments", headers=parent.headers, json={"method": "CreditCard"}
    )
    assert bad_method.status_code == 400
    missing_code = await client.post(
        f"{TUITION}/{i1.id}/payments", headers=parent.headers, json={"method": "BankTransfer"}
    )
    assert missing_code.status_code == 400
    blank_code = await client.post(
        f"{TUITION}/{i1.id}/payments",
        headers=parent.headers,
        json={"method": "BankTransfer", "transactionCode": "   "},
    )
    assert blank_code.status_code == 400
    long_bank_code = await client.post(
        f"{TUITION}/{i1.id}/payments",
        headers=parent.headers,
        json={"method": "BankTransfer", "transactionCode": "A" * 101},
    )
    assert long_bank_code.status_code == 400
    long_cash_code = await client.post(
        f"{TUITION}/{i1.id}/payments",
        headers=parent.headers,
        json={"method": "Cash", "transactionCode": "X" * 101},
    )
    assert long_cash_code.status_code == 400

    # AC-TUITION-05 trên kỳ chưa thanh toán -> 409.
    confirm_before_pay = await client.post(
        f"{TUITION}/{i2.id}/confirm-payment", headers=tutor.headers
    )
    assert confirm_before_pay.status_code == 409
    assert (
        confirm_before_pay.json()["message"]
        == "Kỳ học phí chưa có ghi nhận thanh toán từ phụ huynh."
    )

    # AC-TUITION-03: BankTransfer (bỏ qua amount=1000 của client) và Cash trên kỳ Overdue.
    p1 = expect(
        await client.post(
            f"{TUITION}/{i1.id}/payments",
            headers=parent.headers,
            json={"method": "BankTransfer", "transactionCode": "  VCB123456  ", "amount": 1000},
        ),
        201,
    )
    assert p1["invoiceId"] == str(i1.id)
    assert p1["amount"] == 1_000_000
    assert p1["method"] == "BankTransfer"
    assert p1["transactionCode"] == "VCB123456"
    assert p1["confirmedByTutorAtUtc"] is None

    p2 = expect(
        await client.post(
            f"{TUITION}/{i2.id}/payments",
            headers=parent.headers,
            json={"method": "Cash", "transactionCode": "   "},
        ),
        201,
    )
    assert p2["amount"] == 600_000
    assert p2["method"] == "Cash"
    assert p2["transactionCode"] is None

    # AC-TUITION-04(c): ghi nhận lặp -> 409.
    dup = await client.post(
        f"{TUITION}/{i1.id}/payments", headers=parent.headers, json={"method": "Cash"}
    )
    assert dup.status_code == 409
    assert dup.json()["message"] == "Kỳ học phí này đã được ghi nhận thanh toán."

    # AC-TUITION-05: gia sư xác nhận đã nhận tiền; xác nhận lần hai -> 409.
    confirmed = expect(
        await client.post(f"{TUITION}/{i1.id}/confirm-payment", headers=tutor.headers)
    )
    assert confirmed["id"] == p1["id"]
    assert confirmed["invoiceId"] == str(i1.id)
    assert confirmed["confirmedByTutorAtUtc"] is not None

    dup_confirm = await client.post(f"{TUITION}/{i1.id}/confirm-payment", headers=tutor.headers)
    assert dup_confirm.status_code == 409
    assert dup_confirm.json()["message"] == "Giao dịch này đã được xác nhận nhận tiền trước đó."

    db_session.expire_all()
    assert db_session.get(TuitionInvoice, i1.id).status == "Paid"  # type: ignore[union-attr]
    assert db_session.get(TuitionInvoice, i2.id).status == "Paid"  # type: ignore[union-attr]

    audit_actions = [
        (row.entity_id, row.action, row.from_status, row.to_status)
        for row in db_session.scalars(
            select(AuditLog)
            .where(AuditLog.entity == "TuitionInvoice")
            .order_by(AuditLog.created_at)
        )
    ]
    assert audit_actions == [
        (i1.id, "RecordPayment", "Unpaid", "Paid"),
        (i2.id, "RecordPayment", "Overdue", "Paid"),
        (i1.id, "ConfirmPayment", "Paid", "Paid"),
    ]
    notifications = list(
        db_session.scalars(
            select(Notification).where(Notification.type == NotificationType.TUITION)
        )
    )
    assert [n.recipient_id for n in notifications].count(tutor.user_id) == 2
    tutor_messages = [n.message for n in notifications if n.recipient_id == tutor.user_id]
    assert all("Học sinh Kiểm thử" not in message for message in tutor_messages)
    assert [n.recipient_id for n in notifications].count(parent.user_id) == 1


async def test_ac_tuition_06_nhac_hoc_phi_qua_han_dung_mot_lan(  # AC-TUITION-06, FR-26, NFR-03
    client, db_session: Session, relation, monkeypatch: pytest.MonkeyPatch
) -> None:
    parent, tutor, add_application = relation
    r1 = _seed_roadmap(db_session, tutor=tutor, parent=parent, application=add_application())
    r2 = _seed_roadmap(db_session, tutor=tutor, parent=parent, application=add_application())
    r3 = _seed_roadmap(db_session, tutor=tutor, parent=parent, application=add_application())
    r4 = _seed_roadmap(db_session, tutor=tutor, parent=parent, application=add_application())
    created = datetime(2026, 12, 1, 2, 0, tzinfo=timezone.utc)

    # I1 & I4 Unpaid đến hạn 2026-12-07; I2 đã Paid; I3 hạn 2027-01-07.
    i1 = TuitionInvoice(
        id=uuid4(),
        roadmap_id=r1.id,
        period_month=date(2026, 11, 1),
        session_count=5,
        amount=1_000_000,
        due_date=date(2026, 12, 7),
        status="Unpaid",
        created_at=created,
        updated_at=created,
    )
    i2 = TuitionInvoice(
        id=uuid4(),
        roadmap_id=r2.id,
        period_month=date(2026, 11, 1),
        session_count=3,
        amount=600_000,
        due_date=date(2026, 12, 7),
        status="Paid",
        created_at=created,
        updated_at=created,
    )
    i3 = TuitionInvoice(
        id=uuid4(),
        roadmap_id=r3.id,
        period_month=date(2026, 12, 1),
        session_count=4,
        amount=800_000,
        due_date=date(2027, 1, 7),
        status="Unpaid",
        created_at=created,
        updated_at=created,
    )
    db_session.add_all([i1, i2, i3])
    db_session.commit()

    # Ranh giới 23:55 ngày 07/12/2026 giờ VN: due_date == today_vn nên chưa quá hạn.
    before_midnight_vn = datetime(2026, 12, 7, 23, 55, tzinfo=VIETNAM_TIMEZONE).astimezone(
        timezone.utc
    )
    monkeypatch.setattr("app.services.tuition_billing.utc_now", lambda: before_midnight_vn)
    overdue_jobs = [job for job in build_default_jobs() if job.name == "tuition-overdue-reminder"]
    assert len(overdue_jobs) == 1
    session_factory = sessionmaker(bind=db_session.bind, autoflush=False, expire_on_commit=False)

    sent_emails: list[tuple[UUID, str]] = []

    class CaptureEmailSender:
        def send(
            self,
            *,
            recipient_id: UUID,
            recipient_email: str,
            notification_type: str,
            title: str,
            message: str,
            link: str | None = None,
        ) -> None:
            del recipient_email, title, message, link
            sent_emails.append((recipient_id, notification_type))

    early_run = run_due_jobs(
        overdue_jobs,
        last_runs={},
        now_monotonic=100.0,
        session_factory=session_factory,
        email_sender=CaptureEmailSender(),
    )
    assert {r.name: r.processed for r in early_run} == {"tuition-overdue-reminder": 0}
    db_session.expire_all()
    assert db_session.get(TuitionInvoice, i1.id).status == "Unpaid"  # type: ignore[union-attr]

    # Tắt email phía phụ huynh để kiểm tra tôn trọng cấu hình nhận email cá nhân.
    disable_parent_email = await client.put(
        "/api/notification-preferences",
        headers=parent.headers,
        json={"items": [{"type": NotificationType.TUITION, "emailEnabled": False}]},
    )
    assert disable_parent_email.status_code == 200

    # Ngày 08/12/2026 00:05 giờ VN: chỉ I1 chuyển Overdue, mỗi bên nhận 1 thông báo Tuition.
    dec8_vn = datetime(2026, 12, 8, 0, 5, tzinfo=VIETNAM_TIMEZONE).astimezone(timezone.utc)
    monkeypatch.setattr("app.services.tuition_billing.utc_now", lambda: dec8_vn)
    first_run = run_due_jobs(
        overdue_jobs,
        last_runs={},
        now_monotonic=200.0,
        session_factory=session_factory,
        email_sender=CaptureEmailSender(),
        force=True,
    )
    second_run = run_due_jobs(
        overdue_jobs,
        last_runs={},
        now_monotonic=300.0,
        session_factory=session_factory,
        email_sender=CaptureEmailSender(),
        force=True,
    )
    assert {r.name: r.processed for r in first_run} == {"tuition-overdue-reminder": 1}
    assert {r.name: r.processed for r in second_run} == {"tuition-overdue-reminder": 0}
    assert all(r.succeeded for r in first_run + second_run)

    db_session.expire_all()
    assert db_session.get(TuitionInvoice, i1.id).status == "Overdue"  # type: ignore[union-attr]
    assert db_session.get(TuitionInvoice, i2.id).status == "Paid"  # type: ignore[union-attr]
    assert db_session.get(TuitionInvoice, i3.id).status == "Unpaid"  # type: ignore[union-attr]

    notifications = list(
        db_session.scalars(
            select(Notification).where(Notification.type == NotificationType.TUITION)
        )
    )
    assert len(notifications) == 2
    assert {n.recipient_id for n in notifications} == {parent.user_id, tutor.user_id}
    assert {n.link for n in notifications} == {"/parent/payments", "/tutor/tuition"}
    tutor_messages = [n.message for n in notifications if n.recipient_id == tutor.user_id]
    assert tutor_messages and all(
        "Học sinh Kiểm thử" not in message and "lớp " in message and "phụ huynh " in message
        for message in tutor_messages
    )
    assert sent_emails == [(tutor.user_id, NotificationType.TUITION)]
    assert (
        list(db_session.scalars(select(AuditLog).where(AuditLog.entity == "TuitionInvoice"))) == []
    )

    # Kiểm xử lý nhiều lô với batch_size = 1 cho kỳ quá hạn.
    i4 = TuitionInvoice(
        id=uuid4(),
        roadmap_id=r4.id,
        period_month=date(2026, 11, 1),
        session_count=2,
        amount=400_000,
        due_date=date(2026, 12, 7),
        status="Unpaid",
        created_at=created,
        updated_at=created,
    )
    i5 = TuitionInvoice(
        id=uuid4(),
        roadmap_id=r4.id,
        period_month=date(2026, 10, 1),
        session_count=1,
        amount=200_000,
        due_date=date(2026, 11, 7),
        status="Unpaid",
        created_at=created,
        updated_at=created,
    )
    db_session.add_all([i4, i5])
    db_session.commit()
    billing = TuitionBillingService(
        TuitionInvoiceRepository(db_session),
        NotificationService(NotificationRepository(db_session), LoggingEmailSender()),
    )
    assert billing.mark_overdue_invoices(batch_size=1) == 2
    assert billing.mark_overdue_invoices(batch_size=1) == 0


async def test_ac_tuition_07_phan_quyen_va_pham_vi(  # AC-TUITION-07, FR-24, FR-25
    client, db_session: Session, relation, make_account
) -> None:
    parent, tutor, add_application = relation
    other_parent = make_account(3)
    other_tutor = make_account(2)
    admin = make_account(1)
    roadmap = _seed_roadmap(db_session, tutor=tutor, parent=parent, application=add_application())
    now = datetime(2026, 12, 1, 2, 0, tzinfo=timezone.utc)
    invoice = TuitionInvoice(
        id=uuid4(),
        roadmap_id=roadmap.id,
        period_month=date(2026, 11, 1),
        session_count=2,
        amount=400_000,
        due_date=date(2026, 12, 7),
        status="Unpaid",
        created_at=now,
        updated_at=now,
    )
    db_session.add(invoice)
    db_session.commit()

    # Sai vai trò -> 403.
    assert (
        await client.post(f"{TUITION}/{invoice.id}/confirm-payment", headers=parent.headers)
    ).status_code == 403
    assert (
        await client.post(
            f"{TUITION}/{invoice.id}/payments", headers=tutor.headers, json={"method": "Cash"}
        )
    ).status_code == 403
    assert (await client.get(f"{TUITION}/mine", headers=admin.headers)).status_code == 403
    assert (await client.get(f"{TUITION}/{invoice.id}", headers=admin.headers)).status_code == 403

    # Thiếu xác thực -> 401.
    assert (await client.get(f"{TUITION}/mine")).status_code == 401

    # Ngoài phạm vi / không tồn tại -> 404 với cùng message.
    for headers in (other_parent.headers, other_tutor.headers):
        res_get = await client.get(f"{TUITION}/{invoice.id}", headers=headers)
        assert res_get.status_code == 404
        assert res_get.json()["message"] == "Không tìm thấy kỳ học phí."

    assert (
        await client.post(
            f"{TUITION}/{invoice.id}/payments",
            headers=other_parent.headers,
            json={"method": "Cash"},
        )
    ).status_code == 404
    assert (
        await client.post(f"{TUITION}/{invoice.id}/confirm-payment", headers=other_tutor.headers)
    ).status_code == 404
    assert (await client.get(f"{TUITION}/{uuid4()}", headers=parent.headers)).status_code == 404

    db_session.expire_all()
    assert db_session.get(TuitionInvoice, invoice.id).status == "Unpaid"  # type: ignore[union-attr]


async def test_tuition_dong_thoi_tren_postgresql(  # AC-TUITION-02, AC-TUITION-04(d), NFR-03
    client, db_session: Session, relation, monkeypatch: pytest.MonkeyPatch
) -> None:
    bind = db_session.get_bind()
    if bind.dialect.name != "postgresql":
        pytest.skip("Dùng PostgreSQL để kiểm tra khóa dòng đồng thời.")

    parent, tutor, add_application = relation
    roadmap = _seed_roadmap(db_session, tutor=tutor, parent=parent, application=add_application())
    _add_session(
        db_session, roadmap.id, start_utc=datetime(2026, 11, 5, 12, 0, tzinfo=timezone.utc)
    )

    parent_user = CurrentUserResponse.model_validate(
        expect(await client.get("/api/auth/me", headers=parent.headers))
    )
    tutor_user = CurrentUserResponse.model_validate(
        expect(await client.get("/api/auth/me", headers=tutor.headers))
    )

    # 1. Worker chạy đồng thời không tạo trùng kỳ học phí hay thông báo.
    monkeypatch.setattr("app.services.tuition_billing.utc_now", lambda: BILLING_NOW)
    billing_barrier = Barrier(2, timeout=10)

    def run_billing() -> int:
        with Session(bind, autoflush=False, expire_on_commit=False) as db:
            service = TuitionBillingService(
                TuitionInvoiceRepository(db),
                NotificationService(NotificationRepository(db), LoggingEmailSender()),
            )
            billing_barrier.wait()
            return service.generate_monthly_invoices()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: run_billing(), range(2), timeout=20)) == [0, 1]

    invoices = list(db_session.scalars(select(TuitionInvoice)))
    assert len(invoices) == 1
    invoice_id = invoices[0].id

    # 2. Hai request ghi nhận thanh toán đồng thời: chỉ một 201 và một 409, đúng 1 payment.
    pay_barrier = Barrier(2, timeout=10)
    body = CreatePaymentRequest(method="Cash", transactionCode="A" * 100)

    def run_pay() -> str:
        with Session(bind, autoflush=False, expire_on_commit=False) as db:
            service = TuitionInvoiceService(
                TuitionInvoiceRepository(db),
                AuditLogService(AuditLogRepository(db)),
                NotificationService(NotificationRepository(db), LoggingEmailSender()),
            )
            pay_barrier.wait()
            try:
                service.record_payment(invoice_id, parent_user, body)
                return "Created"
            except ConflictError as error:
                assert str(error) == "Kỳ học phí này đã được ghi nhận thanh toán."
                return "Conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: run_pay(), range(2), timeout=20)) == [
            "Conflict",
            "Created",
        ]

    payments = list(db_session.scalars(select(Payment).where(Payment.invoice_id == invoice_id)))
    assert len(payments) == 1

    # 3. Hai request xác nhận đã nhận tiền đồng thời: đúng một thành công và một 409.
    confirm_barrier = Barrier(2, timeout=10)

    def run_confirm() -> str:
        with Session(bind, autoflush=False, expire_on_commit=False) as db:
            service = TuitionInvoiceService(
                TuitionInvoiceRepository(db),
                AuditLogService(AuditLogRepository(db)),
                NotificationService(NotificationRepository(db), LoggingEmailSender()),
            )
            confirm_barrier.wait()
            try:
                service.confirm_payment(invoice_id, tutor_user)
                return "Confirmed"
            except ConflictError as error:
                assert str(error) == "Giao dịch này đã được xác nhận nhận tiền trước đó."
                return "Conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: run_confirm(), range(2), timeout=20)) == [
            "Confirmed",
            "Conflict",
        ]

    # 4. Hai worker nhắc quá hạn chạy đồng thời: chỉ một cập nhật và gửi thông báo.
    overdue_invoice = TuitionInvoice(
        id=uuid4(),
        roadmap_id=roadmap.id,
        period_month=date(2026, 10, 1),
        session_count=1,
        amount=200_000,
        due_date=date(2026, 11, 7),
        status="Unpaid",
        created_at=BILLING_NOW - timedelta(days=30),
        updated_at=BILLING_NOW - timedelta(days=30),
    )
    db_session.add(overdue_invoice)
    db_session.commit()
    overdue_barrier = Barrier(2, timeout=10)

    def run_overdue() -> int:
        with Session(bind, autoflush=False, expire_on_commit=False) as db:
            service = TuitionBillingService(
                TuitionInvoiceRepository(db),
                NotificationService(NotificationRepository(db), LoggingEmailSender()),
            )
            overdue_barrier.wait()
            return service.mark_overdue_invoices()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: run_overdue(), range(2), timeout=20)) == [0, 1]

    db_session.expire_all()
    refreshed_overdue = db_session.get(TuitionInvoice, overdue_invoice.id)
    assert refreshed_overdue is not None
    assert refreshed_overdue.status == "Overdue"
    tuition_notifications = list(
        db_session.scalars(
            select(Notification).where(Notification.type == NotificationType.TUITION)
        )
    )
    # 2 (billing) + 1 (record_payment) + 1 (confirm_payment) + 2 (overdue_reminder) = 6
    assert len(tuition_notifications) == 6
