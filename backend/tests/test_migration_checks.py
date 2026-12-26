import os
from collections.abc import Generator
from datetime import date, datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Connection, create_engine, make_url, text
from sqlalchemy.exc import IntegrityError

MIGRATED_URL = os.getenv("MIGRATED_DATABASE_URL", "")


def _migrated_database_name() -> str:
    return (make_url(MIGRATED_URL).database or "") if MIGRATED_URL else ""


pytestmark = pytest.mark.skipif(
    "test" not in _migrated_database_name(),
    reason="Cần MIGRATED_DATABASE_URL trỏ tới database test đã chạy alembic upgrade head",
)

Db = tuple[Connection, UUID, UUID]

INSERT_USER = text(
    "INSERT INTO users (id, role_id, full_name, login_identifier, is_active, token_version, "
    "created_at) VALUES (:id, :role_id, '[TEST] Kiểm CHECK', :email, true, 0, now())"
)
INSERT_PROFILE = text(
    "INSERT INTO tutor_profiles (id, tutor_id, title, description, education_level, teaching_mode, "
    "province, teaching_wards, expected_fee_per_session, status, availability, is_default, "
    "reject_reason, reviewed_by, reviewed_at, created_at, updated_at) VALUES (:id, :tutor_id, "
    ":title, :description, :education_level, :teaching_mode, :province, :teaching_wards, "
    ":expected_fee_per_session, :status, :availability, :is_default, :reject_reason, "
    ":reviewed_by, :reviewed_at, now(), now())"
)
INSERT_REQUEST = text(
    "INSERT INTO tutor_requests (id, parent_id, student_id, subject_id, education_level, "
    "teaching_mode, province, ward, sessions_per_week, min_fee, max_fee, requirements, "
    "title, submitted_at, created_at, updated_at) VALUES ("
    ":id, :parent_id, :student_id, (SELECT min(id) FROM subjects), 'UpperSecondary', "
    ":teaching_mode, :province, :ward, 2, :min_fee, :max_fee, 'Dạy Toán', "
    ":title, now(), now(), now())"
)


@pytest.fixture
def db() -> Generator[Db, None, None]:
    engine = create_engine(MIGRATED_URL)
    with engine.connect() as connection:
        transaction = connection.begin()
        tutor_id, admin_id = uuid4(), uuid4()
        for user_id, role_id in ((tutor_id, 2), (admin_id, 1)):
            connection.execute(
                INSERT_USER,
                {"id": user_id, "role_id": role_id, "email": f"test.check.{user_id}@giasu.local"},
            )
        connection.execute(
            text("INSERT INTO tutors (user_id, phone) VALUES (:id, '0912345678')"),
            {"id": tutor_id},
        )
        yield connection, tutor_id, admin_id
        transaction.rollback()
    engine.dispose()


def profile_params(tutor_id: UUID, **overrides: Any) -> dict[str, Any]:
    params: dict[str, Any] = {
        "id": uuid4(),
        "tutor_id": tutor_id,
        "title": "[TEST] Toán THPT luyện thi",
        "description": "Kiểm CHECK sau migration.",
        "education_level": "UpperSecondary",
        "teaching_mode": "Both",
        "province": "Hà Nội",
        "teaching_wards": ["Phường Hoàn Kiếm"],
        "expected_fee_per_session": 200_000,
        "status": "Draft",
        "availability": "Accepting",
        "is_default": False,
        "reject_reason": None,
        "reviewed_by": None,
        "reviewed_at": None,
    }
    params.update(overrides)
    return params


def violated_constraint(connection: Connection, statement: Any, params: dict[str, Any]) -> str:
    savepoint = connection.begin_nested()
    with pytest.raises(IntegrityError) as caught:
        connection.execute(statement, params)
    savepoint.rollback()
    return caught.value.orig.diag.constraint_name  # type: ignore[union-attr]


def test_request_check_khu_vuc_hoc_phi_va_chu_so_huu(db: Db) -> None:
    connection, _, _ = db
    parent_ids = [uuid4(), uuid4()]
    for parent_id in parent_ids:
        connection.execute(
            INSERT_USER,
            {"id": parent_id, "role_id": 3, "email": f"test.request.{parent_id}@giasu.local"},
        )
        connection.execute(
            text("INSERT INTO parents (user_id, phone) VALUES (:id, '0912345678')"),
            {"id": parent_id},
        )
    student_id = uuid4()
    connection.execute(
        text(
            "INSERT INTO students (id, parent_id, full_name, grade_level, created_at) "
            "VALUES (:id, :parent_id, 'Minh An', 11, now())"
        ),
        {"id": student_id, "parent_id": parent_ids[0]},
    )
    valid = {
        "id": uuid4(),
        "parent_id": parent_ids[0],
        "student_id": student_id,
        "teaching_mode": "Online",
        "province": None,
        "ward": None,
        "min_fee": 150_000,
        "max_fee": 250_000,
        "title": None,
    }
    cases = [
        ({"parent_id": parent_ids[1]}, "fk_tutor_requests_parent_student"),
        ({"province": "Hà Nội"}, "ck_tutor_requests_area"),
        ({"teaching_mode": "Offline", "province": "Hà Nội"}, "ck_tutor_requests_area"),
        ({"max_fee": 100_000}, "ck_tutor_requests_fee"),
        ({"title": " "}, "ck_tutor_requests_title"),
        ({"title": "x" * 151}, "ck_tutor_requests_title"),
    ]
    for changes, constraint in cases:
        assert violated_constraint(connection, INSERT_REQUEST, valid | changes) == constraint
    connection.execute(INSERT_REQUEST, valid)


def test_ma_mon_hoc_sinh_tu_id_va_giu_nguyen_danh_muc_seed(db: Db) -> None:
    connection, _, _ = db
    rows = connection.execute(text("SELECT id, name, code FROM subjects ORDER BY id")).all()
    assert rows[0] == (1, "Toán", "SUB-1")
    assert all(code == f"SUB-{subject_id}" for subject_id, _, code in rows)
    new_code = connection.scalar(
        text("INSERT INTO subjects (id, name) VALUES (1000, 'Môn thử') RETURNING code")
    )
    assert new_code == "SUB-1000"


def test_ho_so_hop_le_luu_duoc(db: Db) -> None:
    connection, tutor_id, admin_id = db
    reviewed = {"reviewed_by": admin_id, "reviewed_at": datetime.now(timezone.utc)}

    connection.execute(INSERT_PROFILE, profile_params(tutor_id, is_default=True))
    connection.execute(INSERT_PROFILE, profile_params(tutor_id, status="Approved", **reviewed))
    connection.execute(
        INSERT_PROFILE, profile_params(tutor_id, teaching_mode="Online", teaching_wards=[])
    )


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        ({"expected_fee_per_session": 150_500}, "ck_tutor_profiles_fee"),
        ({"expected_fee_per_session": 2_001_000}, "ck_tutor_profiles_fee"),
        ({"province": "Quận 1"}, "ck_tutor_profiles_province"),
        ({"title": "Ngắn quá"}, "ck_tutor_profiles_title"),
        ({"status": "Busy"}, "ck_tutor_profiles_status"),
        ({"availability": "Busy"}, "ck_tutor_profiles_availability"),
        ({"teaching_mode": "Offline", "teaching_wards": []}, "ck_tutor_profiles_teaching_wards"),
        ({"teaching_wards": [f"Phường {i}" for i in range(6)]}, "ck_tutor_profiles_teaching_wards"),
        ({"status": "Approved"}, "ck_tutor_profiles_reviewed"),
    ],
    ids=[
        "hoc-phi-le",
        "hoc-phi-qua-tran",
        "tinh-ngoai-danh-muc",
        "tieu-de-ngan",
        "trang-thai-la",
        "nhan-day-la",
        "offline-khong-phuong",
        "qua-5-phuong",
        "duyet-thieu-nguoi-duyet",
    ],
)
def test_check_chan_ho_so_sai(db: Db, overrides: dict[str, Any], constraint: str) -> None:  # BR-04
    connection, tutor_id, _ = db

    assert violated_constraint(
        connection, INSERT_PROFILE, profile_params(tutor_id, **overrides)
    ) == (constraint)


def test_tu_choi_phai_co_ly_do(db: Db) -> None:  # BR-05
    connection, tutor_id, admin_id = db
    params = profile_params(
        tutor_id, status="Rejected", reviewed_by=admin_id, reviewed_at=datetime.now(timezone.utc)
    )

    assert violated_constraint(connection, INSERT_PROFILE, params) == (
        "ck_tutor_profiles_reject_reason"
    )


def test_moi_gia_su_chi_mot_ho_so_mac_dinh(db: Db) -> None:  # BR-02
    connection, tutor_id, _ = db
    connection.execute(INSERT_PROFILE, profile_params(tutor_id, is_default=True))

    assert violated_constraint(
        connection, INSERT_PROFILE, profile_params(tutor_id, is_default=True)
    ) == ("ux_tutor_profiles_tutor_id_default")


def test_minh_chung_qua_5mb_bi_chan(db: Db) -> None:  # BR-03
    connection, tutor_id, _ = db
    profile = profile_params(tutor_id)
    connection.execute(INSERT_PROFILE, profile)
    statement = text(
        "INSERT INTO tutor_profile_evidences (id, profile_id, file_ref, file_name, content_type, "
        "size_bytes, created_at) VALUES (:id, :profile_id, :file_ref, 'a.pdf', "
        "'application/pdf', :size, now())"
    )
    params = {"id": uuid4(), "profile_id": profile["id"], "file_ref": f"test/{uuid4()}.pdf"}

    assert violated_constraint(connection, statement, {**params, "size": 5 * 1024 * 1024 + 1}) == (
        "ck_tutor_profile_evidences_size_bytes"
    )


def test_so_dien_thoai_gia_su_sai_bi_chan(db: Db) -> None:  # BR-01
    connection, _, admin_id = db
    statement = text("INSERT INTO tutors (user_id, phone) VALUES (:id, '123')")

    assert violated_constraint(connection, statement, {"id": admin_id}) == "ck_tutors_phone"


def test_seed_du_22_mon(db: Db) -> None:  # BR-24
    connection, _, _ = db

    names = connection.execute(text("SELECT name FROM subjects ORDER BY id")).scalars().all()

    assert len(names) == 22
    assert names[:4] == ["Toán", "Tiếng Việt", "Ngữ văn", "Tiếng Anh"]


def _seed_application_for_checks(connection: Connection, tutor_id: UUID) -> tuple[UUID, UUID]:
    parent_id = uuid4()
    connection.execute(
        INSERT_USER,
        {"id": parent_id, "role_id": 3, "email": f"test.check.{parent_id}@giasu.local"},
    )
    connection.execute(
        text("INSERT INTO parents (user_id, phone) VALUES (:id, '0987654321')"),
        {"id": parent_id},
    )
    student_id, profile_id, request_id, app_id = uuid4(), uuid4(), uuid4(), uuid4()
    connection.execute(
        text(
            "INSERT INTO students (id, parent_id, full_name, grade_level, created_at) "
            "VALUES (:id, :parent_id, '[TEST] Bé An', 9, now())"
        ),
        {"id": student_id, "parent_id": parent_id},
    )
    connection.execute(INSERT_PROFILE, profile_params(tutor_id, id=profile_id))
    connection.execute(
        INSERT_REQUEST,
        {
            "id": request_id,
            "parent_id": parent_id,
            "student_id": student_id,
            "teaching_mode": "Online",
            "province": None,
            "ward": None,
            "min_fee": 100_000,
            "max_fee": 200_000,
            "title": "[TEST] Tin kiểm tra",
        },
    )
    connection.execute(
        text(
            "INSERT INTO tutor_applications (id, request_id, tutor_id, profile_id, introduction, "
            "status, created_at, updated_at) VALUES (:id, :request_id, :tutor_id, :profile_id, "
            "'Em xin ứng tuyển lớp học này ạ.', 'Viewed', now(), now())"
        ),
        {"id": app_id, "request_id": request_id, "tutor_id": tutor_id, "profile_id": profile_id},
    )
    return parent_id, app_id


def test_bao_cao_vi_pham_check_va_khong_trung_dang_xu_ly(db: Db) -> None:  # BR-20
    connection, tutor_id, _ = db
    parent_id, app_id = _seed_application_for_checks(connection, tutor_id)

    insert_report = text(
        "INSERT INTO violation_reports (id, reporter_id, reported_user_id, application_id, "
        "category, description, status, created_at, updated_at) VALUES (:id, :reporter_id, "
        ":reported_user_id, :application_id, :category, :description, :status, now(), now())"
    )
    base = {
        "id": uuid4(),
        "reporter_id": parent_id,
        "reported_user_id": tutor_id,
        "application_id": app_id,
        "category": "NoShow",
        "description": "Gia sư vắng mặt không báo trước.",
        "status": "Submitted",
    }
    assert (
        violated_constraint(connection, insert_report, {**base, "category": "Spam"})
        == "ck_violation_reports_category"
    )
    assert (
        violated_constraint(connection, insert_report, {**base, "description": "Quá ngắn"})
        == "ck_violation_reports_description"
    )
    assert (
        violated_constraint(connection, insert_report, {**base, "reported_user_id": parent_id})
        == "ck_violation_reports_parties_diff"
    )

    connection.execute(insert_report, base)
    assert (
        violated_constraint(connection, insert_report, {**base, "id": uuid4()})
        == "ux_violation_reports_active"
    )


def test_chat_check_va_mot_hoi_thoai_moi_phieu(db: Db) -> None:  # D26
    connection, tutor_id, _ = db
    _, app_id = _seed_application_for_checks(connection, tutor_id)

    conv_id = uuid4()
    insert_conv = text(
        "INSERT INTO conversations (id, application_id, created_at) "
        "VALUES (:id, :application_id, now())"
    )
    connection.execute(insert_conv, {"id": conv_id, "application_id": app_id})
    assert (
        violated_constraint(connection, insert_conv, {"id": uuid4(), "application_id": app_id})
        == "ux_conversations_application_id"
    )

    insert_msg = text(
        "INSERT INTO messages (id, conversation_id, sender_id, content, sent_at) "
        "VALUES (:id, :conversation_id, :sender_id, :content, now())"
    )
    assert (
        violated_constraint(
            connection,
            insert_msg,
            {"id": uuid4(), "conversation_id": conv_id, "sender_id": tutor_id, "content": "   "},
        )
        == "ck_messages_content"
    )


def test_che_tai_tai_khoan_check_va_mot_che_tai_moi_bao_cao(db: Db) -> None:  # FR-31, D23
    connection, tutor_id, admin_id = db
    parent_id, app_id = _seed_application_for_checks(connection, tutor_id)
    report_id = uuid4()
    connection.execute(
        text(
            "INSERT INTO violation_reports (id, reporter_id, reported_user_id, application_id, "
            "category, description, status, handled_by, resolved_at, created_at, updated_at) "
            "VALUES (:id, :reporter_id, :reported_user_id, :application_id, 'NoShow', "
            "'Gia sư bỏ buổi không báo trước.', 'Resolved', :admin_id, now(), now(), now())"
        ),
        {
            "id": report_id,
            "reporter_id": parent_id,
            "reported_user_id": tutor_id,
            "application_id": app_id,
            "admin_id": admin_id,
        },
    )

    insert_sanction = text(
        "INSERT INTO account_sanctions (id, user_id, report_id, type, locked_until, reason, "
        "created_by, created_at) VALUES (:id, :user_id, :report_id, :type, :locked_until, "
        ":reason, :created_by, now())"
    )
    base = {
        "id": uuid4(),
        "user_id": tutor_id,
        "report_id": report_id,
        "type": "FeatureLock",
        "locked_until": datetime.now(timezone.utc) + timedelta(days=30),
        "reason": "Khóa tính năng 30 ngày.",
        "created_by": admin_id,
    }
    assert (
        violated_constraint(
            connection, insert_sanction, {**base, "type": "Ban", "locked_until": None}
        )
        == "ck_account_sanctions_type"
    )
    assert (
        violated_constraint(connection, insert_sanction, {**base, "locked_until": None})
        == "ck_account_sanctions_locked_until"
    )
    assert (
        violated_constraint(connection, insert_sanction, {**base, "type": "Warning"})
        == "ck_account_sanctions_locked_until"
    )
    assert (
        violated_constraint(connection, insert_sanction, {**base, "reason": "   "})
        == "ck_account_sanctions_reason"
    )

    connection.execute(insert_sanction, base)
    assert (
        violated_constraint(connection, insert_sanction, {**base, "id": uuid4()})
        == "ux_account_sanctions_report_id"
    )


def test_bai_kiem_tra_check(db: Db) -> None:  # FR-21, BR-16
    connection, tutor_id, _ = db
    parent_id, app_id = _seed_application_for_checks(connection, tutor_id)
    roadmap_id = uuid4()
    student_id = connection.scalar(
        text(
            "SELECT student_id FROM tutor_requests r "
            "JOIN tutor_applications a ON a.request_id = r.id WHERE a.id = :app_id"
        ),
        {"app_id": app_id},
    )
    subject_id = connection.scalar(text("SELECT min(id) FROM subjects"))
    connection.execute(
        text(
            "INSERT INTO learning_roadmaps (id, application_id, tutor_id, parent_id, student_id, "
            "subject_id, goal, schedule_slots, fee_per_session, start_date, status, "
            "created_at, updated_at) "
            "VALUES (:id, :app_id, :tutor_id, :parent_id, :student_id, :subject_id, "
            "'Đạt 8 điểm Toán cuối kỳ.', "
            "'[{\"dayOfWeek\": 2, \"startTime\": \"19:00\", \"endTime\": \"20:30\"}]'::jsonb, "
            "200000, '2026-12-01', 'Active', now(), now())"
        ),
        {
            "id": roadmap_id,
            "app_id": app_id,
            "tutor_id": tutor_id,
            "parent_id": parent_id,
            "student_id": student_id,
            "subject_id": subject_id,
        },
    )

    insert_assessment = text(
        "INSERT INTO assessments (id, roadmap_id, title, test_date, score, target_score, note, "
        "created_at, updated_at) VALUES (:id, :roadmap_id, :title, :test_date, :score, "
        ":target_score, :note, now(), now())"
    )
    base = {
        "id": uuid4(),
        "roadmap_id": roadmap_id,
        "title": "Kiểm tra 45 phút",
        "test_date": date(2026, 12, 4),
        "score": 8.25,
        "target_score": 8.5,
        "note": "Làm bài tốt.",
    }
    cases = [
        ({"title": "A"}, "ck_assessments_title"),
        ({"title": "X" * 151}, "ck_assessments_title"),
        ({"score": -0.01}, "ck_assessments_score"),
        ({"score": 10.01}, "ck_assessments_score"),
        ({"target_score": -0.01}, "ck_assessments_target_score"),
        ({"target_score": 10.01}, "ck_assessments_target_score"),
        ({"note": "G" * 501}, "ck_assessments_note"),
    ]
    for changes, constraint in cases:
        assert violated_constraint(connection, insert_assessment, base | changes) == constraint
    connection.execute(insert_assessment, base)


def _seed_active_roadmap_for_checks(
    connection: Connection, tutor_id: UUID, *, start_date: date
) -> tuple[UUID, UUID]:
    parent_id, app_id = _seed_application_for_checks(connection, tutor_id)
    roadmap_id = uuid4()
    student_id = connection.scalar(
        text(
            "SELECT student_id FROM tutor_requests r "
            "JOIN tutor_applications a ON a.request_id = r.id WHERE a.id = :app_id"
        ),
        {"app_id": app_id},
    )
    subject_id = connection.scalar(text("SELECT min(id) FROM subjects"))
    connection.execute(
        text(
            "INSERT INTO learning_roadmaps (id, application_id, tutor_id, parent_id, student_id, "
            "subject_id, goal, schedule_slots, fee_per_session, start_date, status, "
            "created_at, updated_at) "
            "VALUES (:id, :app_id, :tutor_id, :parent_id, :student_id, :subject_id, "
            "'Đạt 8 điểm Toán cuối kỳ.', "
            "'[{\"dayOfWeek\": 2, \"startTime\": \"19:00\", \"endTime\": \"20:30\"}]'::jsonb, "
            "200000, :start_date, 'Active', now(), now())"
        ),
        {
            "id": roadmap_id,
            "app_id": app_id,
            "tutor_id": tutor_id,
            "parent_id": parent_id,
            "student_id": student_id,
            "subject_id": subject_id,
            "start_date": start_date,
        },
    )
    return parent_id, roadmap_id


def test_bao_cao_tien_do_check(db: Db) -> None:  # FR-22, FR-23
    connection, tutor_id, _ = db
    _, roadmap_id = _seed_active_roadmap_for_checks(
        connection, tutor_id, start_date=date(2026, 11, 16)
    )

    insert_report = text(
        "INSERT INTO progress_reports (id, roadmap_id, period_start, period_end, "
        "sessions_completed, plan_completion_percent, average_score, is_behind_schedule, "
        "tutor_comment, is_auto, generated_at) VALUES (:id, :roadmap_id, :period_start, "
        ":period_end, :sessions_completed, :plan_completion_percent, :average_score, "
        ":is_behind_schedule, :tutor_comment, :is_auto, now())"
    )
    base = {
        "id": uuid4(),
        "roadmap_id": roadmap_id,
        "period_start": date(2026, 11, 30),
        "period_end": date(2026, 12, 6),
        "sessions_completed": 2,
        "plan_completion_percent": 75.0,
        "average_score": 8.0,
        "is_behind_schedule": False,
        "tutor_comment": "Tiến bộ tốt.",
        "is_auto": True,
    }
    cases = [
        (
            {"period_start": date(2026, 12, 7), "period_end": date(2026, 12, 6)},
            "ck_progress_reports_period_order",
        ),
        ({"sessions_completed": -1}, "ck_progress_reports_sessions_completed"),
        ({"plan_completion_percent": 100.01}, "ck_progress_reports_plan_completion"),
        ({"average_score": 10.01}, "ck_progress_reports_average_score"),
        ({"tutor_comment": "B" * 1001}, "ck_progress_reports_tutor_comment"),
    ]
    for changes, constraint in cases:
        assert violated_constraint(connection, insert_report, base | changes) == constraint

    connection.execute(insert_report, base)
    assert (
        violated_constraint(connection, insert_report, base | {"id": uuid4()})
        == "ux_progress_reports_auto_period"
    )
    connection.execute(insert_report, base | {"id": uuid4(), "is_auto": False})


def test_ky_hoc_phi_va_giao_dich_check(db: Db) -> None:  # FR-24, FR-25, BR-17, BR-18
    connection, tutor_id, _ = db
    parent_id, roadmap_id = _seed_active_roadmap_for_checks(
        connection, tutor_id, start_date=date(2026, 11, 1)
    )

    insert_invoice = text(
        "INSERT INTO tuition_invoices (id, roadmap_id, period_month, session_count, amount, "
        "due_date, status, created_at, updated_at) "
        "VALUES (:id, :roadmap_id, :period_month, :session_count, :amount, "
        ":due_date, :status, now(), now())"
    )
    invoice_id = uuid4()
    invoice_base = {
        "id": invoice_id,
        "roadmap_id": roadmap_id,
        "period_month": date(2026, 11, 1),
        "session_count": 4,
        "amount": 800_000,
        "due_date": date(2026, 12, 7),
        "status": "Unpaid",
    }
    invoice_cases = [
        ({"session_count": 0}, "ck_tuition_invoices_session_count"),
        ({"amount": -1}, "ck_tuition_invoices_amount"),
        ({"due_date": date(2026, 11, 1)}, "ck_tuition_invoices_due_date"),
        ({"status": "Cancelled"}, "ck_tuition_invoices_status"),
        ({"period_month": date(2026, 11, 2)}, "ck_tuition_invoices_period_day"),
    ]
    for changes, constraint in invoice_cases:
        assert violated_constraint(connection, insert_invoice, invoice_base | changes) == constraint
    connection.execute(insert_invoice, invoice_base)
    assert (
        violated_constraint(connection, insert_invoice, invoice_base | {"id": uuid4()})
        == "uq_tuition_invoices_roadmap_period"
    )

    insert_payment = text(
        "INSERT INTO payments (id, invoice_id, amount, method, transaction_code, "
        "recorded_by, paid_at) VALUES (:id, :invoice_id, :amount, :method, "
        ":transaction_code, :recorded_by, now())"
    )
    payment_base = {
        "id": uuid4(),
        "invoice_id": invoice_id,
        "amount": 800_000,
        "method": "BankTransfer",
        "transaction_code": "VCB123456",
        "recorded_by": parent_id,
    }
    payment_cases = [
        ({"amount": -1}, "ck_payments_amount"),
        ({"method": "CreditCard"}, "ck_payments_method"),
        ({"method": "Cash", "transaction_code": "   "}, "ck_payments_transaction_code"),
        ({"method": "Cash", "transaction_code": "X" * 101}, "ck_payments_transaction_code"),
        ({"transaction_code": None}, "ck_payments_bank_transfer_code"),
    ]
    for changes, constraint in payment_cases:
        assert violated_constraint(connection, insert_payment, payment_base | changes) == constraint
    connection.execute(insert_payment, payment_base)
    assert (
        violated_constraint(connection, insert_payment, payment_base | {"id": uuid4()})
        == "uq_payments_invoice_id"
    )


def test_danh_gia_va_co_uy_tin_check(db: Db) -> None:  # FR-27..29, BR-19, D29, D31
    connection, tutor_id, admin_id = db
    parent_id, roadmap_id = _seed_active_roadmap_for_checks(
        connection, tutor_id, start_date=date(2026, 11, 1)
    )

    insert_review = text(
        "INSERT INTO reviews (id, roadmap_id, reviewer_id, reviewee_id, stars, comment, "
        "reply, replied_at, created_at) VALUES (:id, :roadmap_id, :reviewer_id, :reviewee_id, "
        ":stars, :comment, :reply, :replied_at, now())"
    )
    review_base = {
        "id": uuid4(),
        "roadmap_id": roadmap_id,
        "reviewer_id": parent_id,
        "reviewee_id": tutor_id,
        "stars": 5,
        "comment": "Nhiệt tình.",
        "reply": None,
        "replied_at": None,
    }
    review_cases = [
        ({"reviewee_id": parent_id}, "ck_reviews_distinct_parties"),
        ({"stars": 0}, "ck_reviews_stars"),
        ({"stars": 6}, "ck_reviews_stars"),
        ({"comment": "   "}, "ck_reviews_comment"),
        ({"comment": "A" * 1001}, "ck_reviews_comment"),
        ({"reply": "   ", "replied_at": datetime.now(timezone.utc)}, "ck_reviews_reply"),
        ({"reply": "B" * 1001, "replied_at": datetime.now(timezone.utc)}, "ck_reviews_reply"),
        ({"reply": "Cảm ơn"}, "ck_reviews_reply_pair"),
    ]
    for changes, constraint in review_cases:
        assert violated_constraint(connection, insert_review, review_base | changes) == constraint
    connection.execute(insert_review, review_base)
    assert (
        violated_constraint(connection, insert_review, review_base | {"id": uuid4()})
        == "uq_reviews_roadmap_reviewer"
    )

    app_id = connection.scalar(
        text("SELECT application_id FROM learning_roadmaps WHERE id = :id"),
        {"id": roadmap_id},
    )
    report_id = uuid4()
    connection.execute(
        text(
            "INSERT INTO violation_reports (id, reporter_id, reported_user_id, application_id, "
            "category, description, status, created_at, updated_at) "
            "VALUES (:id, :reporter_id, :reported_user_id, :application_id, 'Fraud', "
            "'Mô tả đủ hai mươi ký tự để kiểm tra.', 'Submitted', now(), now())"
        ),
        {
            "id": report_id,
            "reporter_id": parent_id,
            "reported_user_id": tutor_id,
            "application_id": app_id,
        },
    )

    insert_flag = text(
        "INSERT INTO reputation_flags (id, tutor_id, kind, reason, report_id, created_at, "
        "handled_at, handled_by, handling_note) VALUES (:id, :tutor_id, :kind, :reason, "
        ":report_id, now(), :handled_at, :handled_by, :handling_note)"
    )
    flag_base = {
        "id": uuid4(),
        "tutor_id": tutor_id,
        "kind": "LowRating",
        "reason": "3/5 đánh giá 1 sao (60,0%)",
        "report_id": None,
        "handled_at": None,
        "handled_by": None,
        "handling_note": None,
    }
    flag_cases = [
        ({"kind": "Other"}, "ck_reputation_flags_kind"),
        ({"reason": "   "}, "ck_reputation_flags_reason"),
        ({"kind": "FraudReport", "report_id": None}, "ck_reputation_flags_kind_report"),
        ({"kind": "LowRating", "report_id": report_id}, "ck_reputation_flags_kind_report"),
        (
            {
                "handled_at": datetime.now(timezone.utc),
                "handled_by": admin_id,
                "handling_note": None,
            },
            "ck_reputation_flags_handled_fields",
        ),
        (
            {
                "handled_at": datetime.now(timezone.utc),
                "handled_by": admin_id,
                "handling_note": "N" * 501,
            },
            "ck_reputation_flags_handling_note",
        ),
    ]
    for changes, constraint in flag_cases:
        assert violated_constraint(connection, insert_flag, flag_base | changes) == constraint

    connection.execute(insert_flag, flag_base)
    assert (
        violated_constraint(connection, insert_flag, flag_base | {"id": uuid4()})
        == "ux_reputation_flags_open_low_rating"
    )
    fraud_flag = flag_base | {
        "id": uuid4(),
        "kind": "FraudReport",
        "reason": "Bị báo cáo lừa đảo.",
        "report_id": report_id,
    }
    connection.execute(insert_flag, fraud_flag)
    assert (
        violated_constraint(connection, insert_flag, fraud_flag | {"id": uuid4()})
        == "ux_reputation_flags_report_id"
    )


def test_ra_soat_check_va_index_toan_db(db: Db) -> None:  # FR-15, S09-02
    connection, tutor_id, admin_id = db
    parent_id, roadmap_id = _seed_active_roadmap_for_checks(
        connection, tutor_id, start_date=date(2026, 12, 1)
    )
    app_id = connection.scalar(
        text("SELECT application_id FROM learning_roadmaps WHERE id = :id"),
        {"id": roadmap_id},
    )
    request_id = connection.scalar(
        text("SELECT request_id FROM tutor_applications WHERE id = :id"),
        {"id": app_id},
    )
    profile_id = connection.scalar(
        text("SELECT profile_id FROM tutor_applications WHERE id = :id"),
        {"id": app_id},
    )

    assert (
        violated_constraint(
            connection,
            text("UPDATE learning_roadmaps SET ended_at = now() WHERE id = :id"),
            {"id": roadmap_id},
        )
        == "ck_learning_roadmaps_ended_at"
    )

    insert_app = text(
        "INSERT INTO tutor_applications (id, request_id, tutor_id, profile_id, introduction, "
        "trial_note, status, created_at, updated_at) VALUES (:id, :request_id, :tutor_id, "
        ":profile_id, :introduction, :trial_note, 'NotHired', now(), now())"
    )
    app_base = {
        "id": uuid4(),
        "request_id": request_id,
        "tutor_id": tutor_id,
        "profile_id": profile_id,
        "introduction": "Em xin ứng tuyển dạy kèm học sinh.",
        "trial_note": None,
    }
    for changes, constraint in [
        ({"introduction": "   "}, "ck_tutor_applications_introduction"),
        ({"introduction": "G" * 1001}, "ck_tutor_applications_introduction"),
        ({"trial_note": "   "}, "ck_tutor_applications_trial_note"),
        ({"trial_note": "N" * 501}, "ck_tutor_applications_trial_note"),
    ]:
        assert violated_constraint(connection, insert_app, app_base | changes) == constraint

    insert_report = text(
        "INSERT INTO violation_reports (id, reporter_id, reported_user_id, application_id, "
        "category, description, status, evidence_request, resolution, handled_by, "
        "created_at, updated_at) VALUES (:id, :reporter_id, :reported_user_id, "
        ":application_id, 'Other', 'Mô tả hợp lệ đủ hai mươi ký tự.', 'Resolved', "
        ":evidence_request, :resolution, :admin_id, now(), now())"
    )
    report_base = {
        "id": uuid4(),
        "reporter_id": parent_id,
        "reported_user_id": tutor_id,
        "application_id": app_id,
        "evidence_request": None,
        "resolution": "Đã nhắc nhở.",
        "admin_id": admin_id,
    }
    for changes, constraint in [
        ({"evidence_request": "   "}, "ck_violation_reports_evidence_request"),
        ({"evidence_request": "E" * 501}, "ck_violation_reports_evidence_request"),
        ({"resolution": "   "}, "ck_violation_reports_resolution"),
        ({"resolution": "R" * 501}, "ck_violation_reports_resolution"),
    ]:
        assert violated_constraint(connection, insert_report, report_base | changes) == constraint

    insert_audit = text(
        "INSERT INTO audit_logs (id, actor_id, entity, entity_id, action, from_status, "
        "to_status, created_at) VALUES (:id, :actor_id, :entity, :entity_id, :action, "
        ":from_status, :to_status, now())"
    )
    audit_base = {
        "id": uuid4(),
        "actor_id": admin_id,
        "entity": "LearningRoadmap",
        "entity_id": roadmap_id,
        "action": "End",
        "from_status": "Active",
        "to_status": "Ended",
    }
    for changes, constraint in [
        ({"entity": "   "}, "ck_audit_logs_entity"),
        ({"entity": "X" * 101}, "ck_audit_logs_entity"),
        ({"action": "   "}, "ck_audit_logs_action"),
        ({"from_status": "   "}, "ck_audit_logs_from_status"),
        ({"to_status": "   "}, "ck_audit_logs_to_status"),
    ]:
        assert violated_constraint(connection, insert_audit, audit_base | changes) == constraint

    expected_indexes = {
        "ix_tutor_requests_parent_student",
        "ix_tutor_requests_reviewed_by",
        "ix_tutor_applications_profile_id",
        "ix_learning_roadmaps_student_id",
        "ix_learning_roadmaps_subject_id",
        "ix_class_sessions_roadmap_status_start",
        "ix_class_sessions_pending_auto_confirm",
        "ix_reschedule_requests_requested_by",
        "ix_audit_logs_actor_id",
        "ix_violation_reports_application_id",
        "ix_violation_reports_handled_by",
        "ix_reputation_flags_handled_by",
        "ix_tutor_requests_created_at",
        "ix_tutor_requests_recruiting_filters",
        "ix_tutor_applications_tutor_updated",
        "ix_tutor_applications_request_created",
        "ix_learning_roadmaps_status",
        "ix_learning_roadmaps_approved_at",
        "ix_learning_roadmaps_ended_at",
        "ix_audit_logs_entity_created",
        "ix_tutor_profiles_status_submitted",
        "ix_tutor_profiles_status_reviewed",
        "ix_notifications_recipient_created",
        "ix_student_verifications_status_reviewed",
        "ix_violation_reports_created_at",
        "ix_violation_reports_status_resolved",
        "ix_tuition_invoices_period_month",
    }
    existing_indexes = set(
        connection.scalars(text("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'"))
    )
    assert expected_indexes <= existing_indexes

    unindexed_fks = list(
        connection.execute(
            text(
                """
                SELECT c.conrelid::regclass::text AS table_name, c.conname
                FROM pg_constraint c
                JOIN pg_namespace n ON n.oid = c.connamespace
                WHERE c.contype = 'f'
                  AND n.nspname = 'public'
                  AND NOT EXISTS (
                    SELECT 1
                    FROM pg_index i
                    WHERE i.indrelid = c.conrelid
                      AND i.indisvalid
                      AND (
                        SELECT array_agg(u.k ORDER BY u.ord)::int2[]
                        FROM unnest(i.indkey) WITH ORDINALITY AS u(k, ord)
                        WHERE u.ord <= cardinality(c.conkey)
                      ) = c.conkey::int2[]
                  )
                """
            )
        )
    )
    assert unindexed_fks == []
