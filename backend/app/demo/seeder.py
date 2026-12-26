import json
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import UUID, uuid5

from sqlalchemy import delete, func, or_, select, text
from sqlalchemy.orm import Session

from app.core.clock import VIETNAM_TIMEZONE, utc_now
from app.core.config import Settings, get_settings
from app.core.constants import (
    ROLE_ID_ADMIN,
    ROLE_ID_PARENT,
    ROLE_ID_TUTOR,
    Availability,
    NotificationType,
    ReputationFlagKind,
    SanctionType,
    TeachingMode,
    TutorProfileStatus,
    VerificationStatus,
    ViolationCategory,
    ViolationReportStatus,
)
from app.core.recruitment_status import TutorApplicationStatus, TutorRequestStatus
from app.db.models import (
    AccountSanction,
    Assessment,
    AuditLog,
    ClassSession,
    Conversation,
    LearningRoadmap,
    Message,
    Notification,
    NotificationPreference,
    Parent,
    Payment,
    ProgressReport,
    ReputationFlag,
    RescheduleRequest,
    Review,
    RoadmapPlanItem,
    Role,
    SavedTutorRequest,
    Student,
    StudentVerification,
    Subject,
    TuitionInvoice,
    Tutor,
    TutorApplication,
    TutorProfile,
    TutorProfileEvidence,
    TutorProfileSubject,
    TutorRequest,
    User,
    ViolationEvidence,
    ViolationReport,
)
from app.services.reputation import compute_reputation_score
from app.services.tuition_invoices import format_vnd

DEMO_NAMESPACE = UUID("6f4a8e9c-2b51-4e7d-a0d3-9f1c2e4b8a10")

DEFAULT_ADMIN_EMAIL = "admin@giasu.local"
DEFAULT_TUTOR_EMAIL = "giasu.test@giasu.local"
DEFAULT_PARENT_EMAIL = "phuhuynh.test@giasu.local"
DEMO_TUTOR2_EMAIL = "giasu.demo2@giasu.local"
DEMO_PARENT2_EMAIL = "phuhuynh.demo2@giasu.local"
DEMO_PARENT3_EMAIL = "phuhuynh.demo3@giasu.local"
DEMO_PARENT4_EMAIL = "phuhuynh.demo4@giasu.local"
DEMO_PARENT5_EMAIL = "phuhuynh.demo5@giasu.local"

CANONICAL_SUBJECTS: tuple[tuple[int, str], ...] = (
    (1, "Toán"),
    (2, "Tiếng Việt"),
    (3, "Ngữ văn"),
    (4, "Tiếng Anh"),
    (5, "Vật lý"),
    (6, "Hóa học"),
    (7, "Sinh học"),
    (8, "Khoa học tự nhiên"),
    (9, "Lịch sử"),
    (10, "Địa lý"),
    (11, "Tin học"),
    (12, "Tiếng Trung"),
    (13, "Tiếng Nhật"),
    (14, "Tiếng Hàn"),
    (15, "Tiếng Pháp"),
    (16, "IELTS"),
    (17, "TOEIC"),
    (18, "Luyện chữ đẹp"),
    (19, "Vẽ"),
    (20, "Piano"),
    (21, "Guitar"),
    (22, "Lập trình"),
)


def demo_uuid(key: str) -> UUID:
    return uuid5(DEMO_NAMESPACE, key)


@dataclass(frozen=True)
class DemoAccountSpec:
    key: str
    email: str
    full_name: str
    role_id: int
    phone: str | None = None
    verification_status: str = VerificationStatus.UNVERIFIED
    role_name_meta: str = "Parent"


DEMO_ACCOUNT_SPECS: tuple[DemoAccountSpec, ...] = (
    DemoAccountSpec(
        key="user:admin",
        email=DEFAULT_ADMIN_EMAIL,
        full_name="Nguyễn Minh Quân",
        role_id=ROLE_ID_ADMIN,
        role_name_meta="Admin",
    ),
    DemoAccountSpec(
        key="user:tutor1",
        email=DEFAULT_TUTOR_EMAIL,
        full_name="Trần Gia Bảo",
        role_id=ROLE_ID_TUTOR,
        phone="0912345601",
        verification_status=VerificationStatus.VERIFIED,
        role_name_meta="Tutor",
    ),
    DemoAccountSpec(
        key="user:tutor2",
        email=DEMO_TUTOR2_EMAIL,
        full_name="Lê Thảo Vy",
        role_id=ROLE_ID_TUTOR,
        phone="0912345602",
        verification_status=VerificationStatus.PENDING,
        role_name_meta="Tutor",
    ),
    DemoAccountSpec(
        key="user:parent1",
        email=DEFAULT_PARENT_EMAIL,
        full_name="Phạm Lan Anh",
        role_id=ROLE_ID_PARENT,
        phone="0912345611",
        role_name_meta="Parent",
    ),
    DemoAccountSpec(
        key="user:parent2",
        email=DEMO_PARENT2_EMAIL,
        full_name="Nguyễn Hải Nam",
        role_id=ROLE_ID_PARENT,
        phone="0912345612",
        role_name_meta="Parent",
    ),
    DemoAccountSpec(
        key="user:parent3",
        email=DEMO_PARENT3_EMAIL,
        full_name="Vũ Thu Hương",
        role_id=ROLE_ID_PARENT,
        phone="0912345613",
        role_name_meta="Parent",
    ),
    DemoAccountSpec(
        key="user:parent4",
        email=DEMO_PARENT4_EMAIL,
        full_name="Đỗ Quang Minh",
        role_id=ROLE_ID_PARENT,
        phone="0912345614",
        role_name_meta="Parent",
    ),
    DemoAccountSpec(
        key="user:parent5",
        email=DEMO_PARENT5_EMAIL,
        full_name="Hoàng Mỹ Linh",
        role_id=ROLE_ID_PARENT,
        phone="0912345615",
        role_name_meta="Parent",
    ),
)

DEMO_EMAILS = tuple(spec.email for spec in DEMO_ACCOUNT_SPECS)

DEMO_VERIFICATION_KEYS = ("verif:tutor1:approved", "verif:tutor2:pending", "verif:tutor2:rejected")
DEMO_PROFILE_KEYS = (
    "profile:tutor1:approved",
    "profile:tutor1:pending",
    "profile:tutor1:rejected",
    "profile:tutor1:draft",
    "profile:tutor2:approved",
    "profile:tutor2:pending",
)
DEMO_STUDENT_KEYS = (
    "student:p1:1",
    "student:p1:2",
    "student:p2:1",
    "student:p3:1",
    "student:p4:1",
    "student:p5:1",
)
DEMO_REQUEST_KEYS = (
    "request:p1:hired_math",
    "request:p1:recruiting_phys",
    "request:p1:expired_chem",
    "request:p1:pending_eng",
    "request:p1:ended_math8",
    "request:p1:hired_prog",
    "request:p1:rejected_hist",
    "request:p2:behind_ielts",
    "request:p2:closed_lit",
    "request:p2:ended_t2",
    "request:p3:ended_t2",
    "request:p4:ended_t2",
    "request:p5:ended_t2",
)
DEMO_APPLICATION_KEYS = (
    "app:hired_math:t1",
    "app:hired_math:t2_nothired",
    "app:recruiting_phys:t2_trial",
    "app:recruiting_phys:t1_withdrawn",
    "app:expired_chem:t1_viewed",
    "app:expired_chem:t2_pending",
    "app:ended_math8:t1",
    "app:hired_prog:t1",
    "app:behind_ielts:t2",
    "app:p2_ended_t2",
    "app:p3_ended_t2",
    "app:p4_ended_t2",
    "app:p5_ended_t2",
)
DEMO_ROADMAP_KEYS = (
    "roadmap:active_math",
    "roadmap:pending_prog",
    "roadmap:ended_math8",
    "roadmap:behind_ielts",
    "roadmap:t2_rev1",
    "roadmap:t2_rev2",
    "roadmap:t2_rev3",
    "roadmap:t2_rev4",
)
DEMO_SESSION_KEYS = (
    "session:math:completed_prev_1",
    "session:math:completed_prev_2",
    "session:math:completed_curr_1",
    "session:math:pending_confirm",
    "session:math:disputed",
    "session:math:scheduled_next",
    "session:math:cancelled",
    "session:math8:completed_1",
    "session:math8:completed_2",
    "session:ielts:completed_1",
    "session:ielts:scheduled_overdue",
    "session:t2_rev1:c1",
    "session:t2_rev2:c1",
    "session:t2_rev3:c1",
    "session:t2_rev4:c1",
)
DEMO_REVIEW_KEYS = (
    "review:math8:p1_to_t1",
    "review:math8:t1_to_p1",
    "review:math:p1_to_t1",
    "review:t2_r1:p1",
    "review:t2_r2:p2",
    "review:t2_r3:p3",
    "review:t2_r4:p4",
    "review:t2_r5:p5",
)
DEMO_FLAG_KEYS = ("flag:t2:low_rating",)
DEMO_REPORT_KEYS = (
    "report:submitted:t1_vs_p1",
    "report:need_evidence:p2_vs_t2",
    "report:resolved:p3_vs_t2",
)
DEMO_NOTIFICATION_KEYS = tuple(f"notif:{i}" for i in range(1, 13))
DEMO_AUDIT_KEYS = tuple(f"audit:{i}" for i in range(1, 21))


@dataclass(frozen=True)
class DemoSeedSummary:
    users_linked: int
    tutor_profiles: int
    tutor_requests: int
    applications: int
    conversations: int
    roadmaps: int
    sessions: int
    assessments: int
    progress_reports: int
    tuition_invoices: int
    reviews: int
    reputation_flags: int
    violation_reports: int
    notifications: int


def _vn_dt(d: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(d, time(hour, minute), tzinfo=VIETNAM_TIMEZONE).astimezone(timezone.utc)


def _prev_month_first(day: date) -> date:
    first = day.replace(day=1)
    return (first - timedelta(days=1)).replace(day=1)


def _ensure_base_lookups(db: Session) -> None:
    roles = {1: "Quản trị viên", 2: "Sinh viên/Gia sư", 3: "Phụ huynh"}
    existing_roles = {row.id for row in db.scalars(select(Role))}
    for role_id, role_name in roles.items():
        if role_id not in existing_roles:
            db.add(Role(id=role_id, name=role_name))

    existing_subjects = {row.id for row in db.scalars(select(Subject))}
    for subject_id, subject_name in CANONICAL_SUBJECTS:
        if subject_id not in existing_subjects:
            db.add(Subject(id=subject_id, name=subject_name))
    db.flush()


def _supabase_ensure_user(settings: Settings, spec: DemoAccountSpec, password: str) -> UUID:
    secret = settings.supabase_secret_key.get_secret_value() if settings.supabase_secret_key else ""
    if not secret:
        raise RuntimeError("Thiếu SUPABASE_SECRET_KEY để tạo tài khoản Supabase Auth cho demo.")

    base_url = settings.supabase_url.rstrip("/")
    headers = {
        "apikey": secret,
        "Authorization": f"Bearer {secret}",
        "Content-Type": "application/json",
    }
    create_payload = json.dumps(
        {
            "email": spec.email,
            "password": password,
            "email_confirm": True,
            "user_metadata": {
                "full_name": spec.full_name,
                "role": spec.role_name_meta,
            },
        }
    ).encode("utf-8")
    req = Request(
        f"{base_url}/auth/v1/admin/users", data=create_payload, headers=headers, method="POST"
    )
    try:
        with urlopen(req, timeout=15) as resp:  # noqa: S310
            data = json.loads(resp.read().decode("utf-8"))
            return UUID(data["id"])
    except HTTPError as exc:
        if exc.code not in (400, 409, 422):
            raise RuntimeError(
                f"Supabase Auth admin API lỗi HTTP {exc.code} cho {spec.email}."
            ) from exc
    except (URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Không kết nối được Supabase Auth admin API cho {spec.email}.") from exc

    # Đã tồn tại trên Supabase Auth -> tra cứu theo danh sách admin users.
    page = 1
    while page <= 20:
        list_req = Request(
            f"{base_url}/auth/v1/admin/users?page={page}&per_page=100",
            headers=headers,
            method="GET",
        )
        with urlopen(list_req, timeout=15) as resp:  # noqa: S310
            payload: dict[str, Any] = json.loads(resp.read().decode("utf-8"))
        users_list = payload.get("users", [])
        for entry in users_list:
            if str(entry.get("email", "")).lower() == spec.email.lower():
                return UUID(entry["id"])
        if len(users_list) < 100:
            break
        page += 1
    raise RuntimeError(f"Không tìm thấy auth user cho {spec.email} trên Supabase Auth.")


def _ensure_local_auth_user(db: Session, auth_id: UUID) -> None:
    if db.bind is None or db.bind.dialect.name != "postgresql":
        return
    has_auth = db.execute(text("SELECT to_regclass('auth.users')")).scalar() is not None
    if has_auth:
        db.execute(
            text("INSERT INTO auth.users (id) VALUES (:id) ON CONFLICT DO NOTHING"),
            {"id": auth_id},
        )


def _resolve_or_create_users(
    db: Session,
    *,
    now: datetime,
    ensure_local_auth: bool,
    ensure_supabase_auth: bool,
    supabase_password: str | None,
    settings: Settings,
) -> dict[str, UUID]:
    resolved: dict[str, UUID] = {}
    is_pg = db.bind is not None and db.bind.dialect.name == "postgresql"

    for spec in DEMO_ACCOUNT_SPECS:
        user = db.scalar(
            select(User).where(func.lower(User.login_identifier) == spec.email.lower())
        )
        if user is None:
            auth_user_id: UUID | None = None
            if ensure_supabase_auth:
                if not supabase_password:
                    raise ValueError("Cần DEMO_USER_PASSWORD khi bật --ensure-supabase-auth.")
                auth_user_id = _supabase_ensure_user(settings, spec, supabase_password)
            elif ensure_local_auth and is_pg:
                auth_user_id = demo_uuid(f"auth:{spec.key}")
                _ensure_local_auth_user(db, auth_user_id)

            user = User(
                id=demo_uuid(spec.key),
                auth_user_id=auth_user_id,
                role_id=spec.role_id,
                full_name=spec.full_name,
                login_identifier=spec.email.lower(),
                credential_reference=None,
                is_active=True,
                token_version=0,
                created_at=now - timedelta(days=90),
            )
            db.add(user)
            db.flush()
        elif ensure_supabase_auth and user.auth_user_id is None:
            if not supabase_password:
                raise ValueError("Cần DEMO_USER_PASSWORD khi bật --ensure-supabase-auth.")
            user.auth_user_id = _supabase_ensure_user(settings, spec, supabase_password)
            db.flush()

        resolved[spec.key] = user.id

        if spec.role_id == ROLE_ID_TUTOR:
            tutor = db.get(Tutor, user.id)
            if tutor is None:
                db.add(
                    Tutor(
                        user_id=user.id,
                        phone=spec.phone or "0912345600",
                        verification_status=spec.verification_status,
                    )
                )
        elif spec.role_id == ROLE_ID_PARENT:
            parent = db.get(Parent, user.id)
            if parent is None:
                db.add(Parent(user_id=user.id, phone=spec.phone or "0912345610"))

    db.flush()
    return resolved


def reset_demo_data(db: Session) -> None:
    """Xóa sạch dữ liệu demo theo thứ tự phụ thuộc khóa ngoại mà không đụng tài khoản thật."""
    verif_ids = [demo_uuid(k) for k in DEMO_VERIFICATION_KEYS]
    profile_ids = [demo_uuid(k) for k in DEMO_PROFILE_KEYS]
    student_ids = [demo_uuid(k) for k in DEMO_STUDENT_KEYS]
    request_ids = [demo_uuid(k) for k in DEMO_REQUEST_KEYS]
    application_ids = [demo_uuid(k) for k in DEMO_APPLICATION_KEYS]
    roadmap_ids = [demo_uuid(k) for k in DEMO_ROADMAP_KEYS]
    session_ids = [demo_uuid(k) for k in DEMO_SESSION_KEYS]
    # Kỳ do worker tạo dùng UUID ngẫu nhiên, chỉ dọn kỳ thuộc lộ trình demo.
    invoice_ids = list(
        db.scalars(select(TuitionInvoice.id).where(TuitionInvoice.roadmap_id.in_(roadmap_ids)))
    )
    review_ids = [demo_uuid(k) for k in DEMO_REVIEW_KEYS]
    flag_ids = [demo_uuid(k) for k in DEMO_FLAG_KEYS]
    report_ids = [demo_uuid(k) for k in DEMO_REPORT_KEYS]
    notif_ids = [demo_uuid(k) for k in DEMO_NOTIFICATION_KEYS]
    audit_ids = [demo_uuid(k) for k in DEMO_AUDIT_KEYS]
    conv_ids = [demo_uuid(f"conv:{k}") for k in DEMO_APPLICATION_KEYS]

    tracked_entities = (
        *verif_ids,
        *profile_ids,
        *request_ids,
        *application_ids,
        *roadmap_ids,
        *session_ids,
        *invoice_ids,
        *review_ids,
        *flag_ids,
        *report_ids,
    )

    db.execute(delete(Notification).where(Notification.id.in_(notif_ids)))
    db.execute(
        delete(AuditLog).where(
            or_(AuditLog.id.in_(audit_ids), AuditLog.entity_id.in_(tracked_entities))
        )
    )
    db.execute(
        delete(ReputationFlag).where(
            or_(ReputationFlag.id.in_(flag_ids), ReputationFlag.report_id.in_(report_ids))
        )
    )
    db.execute(delete(AccountSanction).where(AccountSanction.report_id.in_(report_ids)))
    db.execute(delete(ViolationEvidence).where(ViolationEvidence.report_id.in_(report_ids)))
    db.execute(delete(ViolationReport).where(ViolationReport.id.in_(report_ids)))
    db.execute(delete(Review).where(Review.id.in_(review_ids)))
    db.execute(delete(Payment).where(Payment.invoice_id.in_(invoice_ids)))
    db.execute(delete(TuitionInvoice).where(TuitionInvoice.id.in_(invoice_ids)))
    db.execute(delete(ProgressReport).where(ProgressReport.roadmap_id.in_(roadmap_ids)))
    db.execute(delete(Assessment).where(Assessment.roadmap_id.in_(roadmap_ids)))
    db.execute(delete(RescheduleRequest).where(RescheduleRequest.session_id.in_(session_ids)))
    db.execute(delete(ClassSession).where(ClassSession.id.in_(session_ids)))
    db.execute(delete(RoadmapPlanItem).where(RoadmapPlanItem.roadmap_id.in_(roadmap_ids)))
    db.execute(delete(LearningRoadmap).where(LearningRoadmap.id.in_(roadmap_ids)))
    db.execute(delete(Message).where(Message.conversation_id.in_(conv_ids)))
    db.execute(delete(Conversation).where(Conversation.id.in_(conv_ids)))
    db.execute(delete(TutorApplication).where(TutorApplication.id.in_(application_ids)))
    db.execute(delete(SavedTutorRequest).where(SavedTutorRequest.request_id.in_(request_ids)))
    db.execute(delete(TutorRequest).where(TutorRequest.id.in_(request_ids)))
    db.execute(delete(Student).where(Student.id.in_(student_ids)))
    db.execute(delete(StudentVerification).where(StudentVerification.id.in_(verif_ids)))
    db.execute(delete(TutorProfileEvidence).where(TutorProfileEvidence.profile_id.in_(profile_ids)))
    db.execute(delete(TutorProfileSubject).where(TutorProfileSubject.profile_id.in_(profile_ids)))
    db.execute(delete(TutorProfile).where(TutorProfile.id.in_(profile_ids)))
    db.commit()


def seed_demo_data(
    db: Session,
    *,
    prepare_tuition: bool = False,
    reset_first: bool = False,
    ensure_local_auth: bool = False,
    ensure_supabase_auth: bool = False,
    supabase_password: str | None = None,
    settings: Settings | None = None,
) -> DemoSeedSummary:
    """Nạp dữ liệu demo trọn vòng đời cho 3 vai trò Admin, Gia sư, Phụ huynh (S10-03)."""
    if reset_first:
        reset_demo_data(db)

    active_settings = settings or get_settings()
    _ensure_base_lookups(db)

    now = utc_now().replace(microsecond=0)
    today_vn = now.astimezone(VIETNAM_TIMEZONE).date()
    users = _resolve_or_create_users(
        db,
        now=now,
        ensure_local_auth=ensure_local_auth,
        ensure_supabase_auth=ensure_supabase_auth,
        supabase_password=supabase_password,
        settings=active_settings,
    )

    admin_id = users["user:admin"]
    t1_id = users["user:tutor1"]
    t2_id = users["user:tutor2"]
    p1_id = users["user:parent1"]
    p2_id = users["user:parent2"]
    p3_id = users["user:parent3"]
    p4_id = users["user:parent4"]
    p5_id = users["user:parent5"]

    # Đã seed trọn bộ thì chỉ cập nhật điểm uy tín nếu thiếu và trả thống kê.
    if db.get(LearningRoadmap, demo_uuid("roadmap:active_math")) is not None:
        counts = DemoSeedSummary(
            users_linked=len(users),
            tutor_profiles=db.scalar(
                select(func.count(TutorProfile.id)).where(
                    TutorProfile.id.in_([demo_uuid(k) for k in DEMO_PROFILE_KEYS])
                )
            )
            or 0,
            tutor_requests=db.scalar(
                select(func.count(TutorRequest.id)).where(
                    TutorRequest.id.in_([demo_uuid(k) for k in DEMO_REQUEST_KEYS])
                )
            )
            or 0,
            applications=len(DEMO_APPLICATION_KEYS),
            conversations=4,
            roadmaps=len(DEMO_ROADMAP_KEYS),
            sessions=len(DEMO_SESSION_KEYS),
            assessments=3,
            progress_reports=2,
            tuition_invoices=db.scalar(
                select(func.count(TuitionInvoice.id)).where(
                    TuitionInvoice.roadmap_id.in_([demo_uuid(k) for k in DEMO_ROADMAP_KEYS])
                )
            )
            or 0,
            reviews=len(DEMO_REVIEW_KEYS),
            reputation_flags=len(DEMO_FLAG_KEYS),
            violation_reports=len(DEMO_REPORT_KEYS),
            notifications=db.scalar(
                select(func.count(Notification.id)).where(
                    Notification.id.in_([demo_uuid(k) for k in DEMO_NOTIFICATION_KEYS])
                )
            )
            or 0,
        )
        db.commit()
        return counts

    # 1. Xác thực sinh viên (VERIFY)
    verifs = [
        StudentVerification(
            id=demo_uuid("verif:tutor1:approved"),
            tutor_id=t1_id,
            university="Đại học Bách Khoa TP.HCM",
            student_code="2210001",
            evidence_file_ref=f"demo/verifications/{t1_id}/the-sv.png",
            status=VerificationStatus.VERIFIED,
            reviewed_by=admin_id,
            reviewed_at=now - timedelta(days=40),
            created_at=now - timedelta(days=41),
        ),
        StudentVerification(
            id=demo_uuid("verif:tutor2:rejected"),
            tutor_id=t2_id,
            university="Đại học Sư Phạm TP.HCM",
            student_code="4801104",
            evidence_file_ref=f"demo/verifications/{t2_id}/old-blur.png",
            status=VerificationStatus.REJECTED,
            reject_reason="Ảnh thẻ sinh viên bị mờ mã số, vui lòng chụp rõ nét hơn.",
            reviewed_by=admin_id,
            reviewed_at=now - timedelta(days=12),
            created_at=now - timedelta(days=13),
        ),
        StudentVerification(
            id=demo_uuid("verif:tutor2:pending"),
            tutor_id=t2_id,
            university="Đại học Sư Phạm TP.HCM",
            student_code="4801104",
            evidence_file_ref=f"demo/verifications/{t2_id}/the-sv-moi.png",
            status=VerificationStatus.PENDING,
            created_at=now - timedelta(days=1),
        ),
    ]
    db.add_all(verifs)

    t1_tutor = db.get(Tutor, t1_id)
    assert t1_tutor is not None
    t1_tutor.verification_status = VerificationStatus.VERIFIED
    t2_tutor = db.get(Tutor, t2_id)
    assert t2_tutor is not None
    t2_tutor.verification_status = VerificationStatus.PENDING

    # 2. Hồ sơ gia sư (PROFILE) — tôn trọng ràng buộc mỗi gia sư chỉ 1 is_default = true
    t1_has_default = (
        db.scalar(
            select(TutorProfile.id).where(
                TutorProfile.tutor_id == t1_id, TutorProfile.is_default.is_(True)
            )
        )
        is not None
    )
    t2_has_default = (
        db.scalar(
            select(TutorProfile.id).where(
                TutorProfile.tutor_id == t2_id, TutorProfile.is_default.is_(True)
            )
        )
        is not None
    )

    p_t1_approved = TutorProfile(
        id=demo_uuid("profile:tutor1:approved"),
        tutor_id=t1_id,
        title="[DEMO] Gia sư Toán & Vật lý THPT luyện thi đại học",
        description="Sinh viên năm 3 Khoa Khoa học & Kỹ thuật Máy tính, kinh nghiệm 2 năm kèm 1-1.",
        education_level="UpperSecondary",
        teaching_mode=TeachingMode.BOTH,
        province="TP. Hồ Chí Minh",
        teaching_wards=["Phường Bến Nghé", "Phường Thảo Điền", "Phường Linh Trung"],
        expected_fee_per_session=220_000,
        status=TutorProfileStatus.APPROVED,
        availability=Availability.ACCEPTING,
        is_default=not t1_has_default,
        submitted_at=now - timedelta(days=40),
        reviewed_by=admin_id,
        reviewed_at=now - timedelta(days=39),
        created_at=now - timedelta(days=41),
        updated_at=now - timedelta(days=39),
    )
    p_t1_pending = TutorProfile(
        id=demo_uuid("profile:tutor1:pending"),
        tutor_id=t1_id,
        title="[DEMO] Gia sư Lập trình Python & Tin học THCS/THPT",
        description="Hướng dẫn tư duy thuật toán, Python cơ bản và ôn thi Tin học trẻ.",
        education_level="LowerSecondary",
        teaching_mode=TeachingMode.ONLINE,
        province="TP. Hồ Chí Minh",
        teaching_wards=[],
        expected_fee_per_session=250_000,
        status=TutorProfileStatus.PENDING_REVIEW,
        availability=Availability.ACCEPTING,
        is_default=False,
        submitted_at=now - timedelta(hours=10),
        created_at=now - timedelta(days=2),
        updated_at=now - timedelta(hours=10),
    )
    p_t1_rejected = TutorProfile(
        id=demo_uuid("profile:tutor1:rejected"),
        tutor_id=t1_id,
        title="[DEMO] Hồ sơ gia sư Hóa học THCS cơ bản",
        description="Bổ sung kiến thức nền tảng Hóa lớp 8–9.",
        education_level="LowerSecondary",
        teaching_mode=TeachingMode.OFFLINE,
        province="TP. Hồ Chí Minh",
        teaching_wards=["Phường Đa Kao"],
        expected_fee_per_session=180_000,
        status=TutorProfileStatus.REJECTED,
        availability=Availability.PAUSED,
        is_default=False,
        reject_reason="Minh chứng bảng điểm học kỳ gần nhất còn thiếu chữ ký xác nhận.",
        submitted_at=now - timedelta(days=15),
        reviewed_by=admin_id,
        reviewed_at=now - timedelta(days=14),
        created_at=now - timedelta(days=16),
        updated_at=now - timedelta(days=14),
    )
    p_t1_draft = TutorProfile(
        id=demo_uuid("profile:tutor1:draft"),
        tutor_id=t1_id,
        title="[DEMO] Hồ sơ nháp gia sư Toán Tiểu học",
        description="Rèn tư duy tính nhẩm và giải toán có lời văn cho học sinh cấp 1.",
        education_level="Primary",
        teaching_mode=TeachingMode.OFFLINE,
        province="TP. Hồ Chí Minh",
        teaching_wards=["Phường Tân Định"],
        expected_fee_per_session=160_000,
        status=TutorProfileStatus.DRAFT,
        availability=Availability.ACCEPTING,
        is_default=False,
        created_at=now - timedelta(days=1),
        updated_at=now - timedelta(days=1),
    )
    p_t2_approved = TutorProfile(
        id=demo_uuid("profile:tutor2:approved"),
        tutor_id=t2_id,
        title="[DEMO] Gia sư Tiếng Anh & Ngữ văn giao tiếp – luyện IELTS",
        description="IELTS 7.5, chuyên sửa phát âm và luyện viết học thuật cho học sinh cấp 2–3.",
        education_level="UpperSecondary",
        teaching_mode=TeachingMode.BOTH,
        province="TP. Hồ Chí Minh",
        teaching_wards=["Phường Võ Thị Sáu", "Phường Bến Thành"],
        expected_fee_per_session=240_000,
        status=TutorProfileStatus.APPROVED,
        availability=Availability.ACCEPTING,
        is_default=not t2_has_default,
        submitted_at=now - timedelta(days=45),
        reviewed_by=admin_id,
        reviewed_at=now - timedelta(days=44),
        created_at=now - timedelta(days=46),
        updated_at=now - timedelta(days=44),
    )
    p_t2_pending = TutorProfile(
        id=demo_uuid("profile:tutor2:pending"),
        tutor_id=t2_id,
        title="[DEMO] Gia sư Luyện viết Ngữ văn THPT chuyên sâu",
        description="Hệ thống dàn ý nghị luận xã hội và nghị luận văn học trọng tâm.",
        education_level="UpperSecondary",
        teaching_mode=TeachingMode.ONLINE,
        province="TP. Hồ Chí Minh",
        teaching_wards=[],
        expected_fee_per_session=200_000,
        status=TutorProfileStatus.PENDING_REVIEW,
        availability=Availability.ACCEPTING,
        is_default=False,
        submitted_at=now - timedelta(hours=6),
        created_at=now - timedelta(days=1),
        updated_at=now - timedelta(hours=6),
    )
    profiles = [p_t1_approved, p_t1_pending, p_t1_rejected, p_t1_draft, p_t2_approved, p_t2_pending]
    db.add_all(profiles)
    db.flush()

    profile_subject_pairs = [
        (p_t1_approved.id, 1),
        (p_t1_approved.id, 5),
        (p_t1_pending.id, 11),
        (p_t1_pending.id, 22),
        (p_t1_rejected.id, 6),
        (p_t1_draft.id, 1),
        (p_t2_approved.id, 4),
        (p_t2_approved.id, 16),
        (p_t2_approved.id, 3),
        (p_t2_pending.id, 3),
    ]
    db.add_all(
        [TutorProfileSubject(profile_id=pid, subject_id=sid) for pid, sid in profile_subject_pairs]
    )
    db.add_all(
        [
            TutorProfileEvidence(
                id=demo_uuid("evid:t1:approved"),
                profile_id=p_t1_approved.id,
                file_ref=f"demo/profiles/{p_t1_approved.id}/bang-diem.pdf",
                file_name="bang-diem-dai-hoc.pdf",
                content_type="application/pdf",
                size_bytes=245_120,
                created_at=now - timedelta(days=40),
            ),
            TutorProfileEvidence(
                id=demo_uuid("evid:t1:pending"),
                profile_id=p_t1_pending.id,
                file_ref=f"demo/profiles/{p_t1_pending.id}/chung-chi-python.png",
                file_name="chung-chi-python.png",
                content_type="image/png",
                size_bytes=182_400,
                created_at=now - timedelta(days=2),
            ),
            TutorProfileEvidence(
                id=demo_uuid("evid:t2:approved"),
                profile_id=p_t2_approved.id,
                file_ref=f"demo/profiles/{p_t2_approved.id}/ielts-75.pdf",
                file_name="ielts-75.pdf",
                content_type="application/pdf",
                size_bytes=312_000,
                created_at=now - timedelta(days=45),
            ),
            TutorProfileEvidence(
                id=demo_uuid("evid:t2:pending"),
                profile_id=p_t2_pending.id,
                file_ref=f"demo/profiles/{p_t2_pending.id}/giai-nhi-van.png",
                file_name="giai-nhi-van.png",
                content_type="image/png",
                size_bytes=190_000,
                created_at=now - timedelta(days=1),
            ),
        ]
    )

    # 3. Học sinh & Tin tìm gia sư (REQUEST)
    s_p1_1 = Student(
        id=demo_uuid("student:p1:1"),
        parent_id=p1_id,
        full_name="Phạm Minh Khang",
        grade_level=11,
        created_at=now - timedelta(days=50),
    )
    s_p1_2 = Student(
        id=demo_uuid("student:p1:2"),
        parent_id=p1_id,
        full_name="Phạm Bảo Ngọc",
        grade_level=8,
        created_at=now - timedelta(days=49),
    )
    s_p2_1 = Student(
        id=demo_uuid("student:p2:1"),
        parent_id=p2_id,
        full_name="Nguyễn Hải Đăng",
        grade_level=10,
        created_at=now - timedelta(days=60),
    )
    s_p3_1 = Student(
        id=demo_uuid("student:p3:1"),
        parent_id=p3_id,
        full_name="Vũ Gia Hân",
        grade_level=10,
        created_at=now - timedelta(days=60),
    )
    s_p4_1 = Student(
        id=demo_uuid("student:p4:1"),
        parent_id=p4_id,
        full_name="Đỗ Bảo Lâm",
        grade_level=11,
        created_at=now - timedelta(days=60),
    )
    s_p5_1 = Student(
        id=demo_uuid("student:p5:1"),
        parent_id=p5_id,
        full_name="Hoàng Khánh An",
        grade_level=12,
        created_at=now - timedelta(days=60),
    )
    db.add_all([s_p1_1, s_p1_2, s_p2_1, s_p3_1, s_p4_1, s_p5_1])
    db.flush()

    r_hired_math = TutorRequest(
        id=demo_uuid("request:p1:hired_math"),
        parent_id=p1_id,
        student_id=s_p1_1.id,
        subject_id=1,
        title="[DEMO] Tìm gia sư Toán 11 ôn thi học kỳ",
        education_level="UpperSecondary",
        teaching_mode=TeachingMode.BOTH,
        province="TP. Hồ Chí Minh",
        ward="Phường Bến Nghé",
        address="45 Lê Lợi, Phường Bến Nghé",
        sessions_per_week=2,
        min_fee=200_000,
        max_fee=260_000,
        requirements="Kèm sát phần đạo hàm, lượng giác và luyện đề kiểm tra 1 tiết.",
        status=TutorRequestStatus.HIRED,
        submitted_at=now - timedelta(days=36),
        reviewed_by=admin_id,
        reviewed_at=now - timedelta(days=35),
        expires_at=now - timedelta(days=5),
        created_at=now - timedelta(days=36),
        updated_at=now - timedelta(days=33),
    )
    r_recruiting_phys = TutorRequest(
        id=demo_uuid("request:p1:recruiting_phys"),
        parent_id=p1_id,
        student_id=s_p1_1.id,
        subject_id=5,
        title="[DEMO] Tìm gia sư Vật lý 11 khu vực Thảo Điền",
        education_level="UpperSecondary",
        teaching_mode=TeachingMode.OFFLINE,
        province="TP. Hồ Chí Minh",
        ward="Phường Thảo Điền",
        address="18 Xuân Thủy",
        sessions_per_week=2,
        min_fee=200_000,
        max_fee=250_000,
        requirements="Củng cố phần điện trường và mạch điện, dạy tối thứ 3 và thứ 6.",
        status=TutorRequestStatus.RECRUITING,
        submitted_at=now - timedelta(days=4),
        reviewed_by=admin_id,
        reviewed_at=now - timedelta(days=3),
        expires_at=now + timedelta(days=27),
        created_at=now - timedelta(days=4),
        updated_at=now - timedelta(days=3),
    )
    r_expired_chem = TutorRequest(
        id=demo_uuid("request:p1:expired_chem"),
        parent_id=p1_id,
        student_id=s_p1_2.id,
        subject_id=6,
        title="[DEMO] Tìm gia sư Hóa học lớp 8 (đã quá hạn 30 ngày)",
        education_level="LowerSecondary",
        teaching_mode=TeachingMode.ONLINE,
        province=None,
        ward=None,
        address=None,
        sessions_per_week=2,
        min_fee=150_000,
        max_fee=220_000,
        requirements="Hệ thống hóa phương trình hóa học và bài tập mol cho học sinh lớp 8.",
        status=TutorRequestStatus.RECRUITING,
        submitted_at=now - timedelta(days=33),
        reviewed_by=admin_id,
        reviewed_at=now - timedelta(days=32),
        expires_at=now - timedelta(days=2),
        expiry_reminded_at=now - timedelta(days=2),
        created_at=now - timedelta(days=33),
        updated_at=now - timedelta(days=2),
    )
    r_pending_eng = TutorRequest(
        id=demo_uuid("request:p1:pending_eng"),
        parent_id=p1_id,
        student_id=s_p1_2.id,
        subject_id=4,
        title="[DEMO] Tìm gia sư Tiếng Anh lớp 8 chờ duyệt",
        education_level="LowerSecondary",
        teaching_mode=TeachingMode.BOTH,
        province="TP. Hồ Chí Minh",
        ward="Phường Bến Nghé",
        address="45 Lê Lợi, Phường Bến Nghé",
        sessions_per_week=2,
        min_fee=180_000,
        max_fee=240_000,
        requirements="Ôn ngữ pháp và giao tiếp chuẩn bị lên lớp 9.",
        status=TutorRequestStatus.PENDING_REVIEW,
        submitted_at=now - timedelta(hours=5),
        created_at=now - timedelta(hours=5),
        updated_at=now - timedelta(hours=5),
    )
    r_ended_math8 = TutorRequest(
        id=demo_uuid("request:p1:ended_math8"),
        parent_id=p1_id,
        student_id=s_p1_2.id,
        subject_id=1,
        title="[DEMO] Gia sư Toán lớp 8 (đã hoàn thành khóa học)",
        education_level="LowerSecondary",
        teaching_mode=TeachingMode.ONLINE,
        province=None,
        ward=None,
        address=None,
        sessions_per_week=2,
        min_fee=180_000,
        max_fee=230_000,
        requirements="Ôn tập chuyên đề hình học và đại số học kỳ trước.",
        status=TutorRequestStatus.HIRED,
        submitted_at=now - timedelta(days=75),
        reviewed_by=admin_id,
        reviewed_at=now - timedelta(days=74),
        expires_at=now - timedelta(days=44),
        created_at=now - timedelta(days=75),
        updated_at=now - timedelta(days=10),
    )
    r_hired_prog = TutorRequest(
        id=demo_uuid("request:p1:hired_prog"),
        parent_id=p1_id,
        student_id=s_p1_2.id,
        subject_id=22,
        title="[DEMO] Kèm Lập trình Python cơ bản (chờ phụ huynh duyệt lộ trình)",
        education_level="LowerSecondary",
        teaching_mode=TeachingMode.ONLINE,
        province=None,
        ward=None,
        address=None,
        sessions_per_week=2,
        min_fee=200_000,
        max_fee=260_000,
        requirements="Học Python căn bản qua bài tập tư duy thuật toán.",
        status=TutorRequestStatus.HIRED,
        submitted_at=now - timedelta(days=8),
        reviewed_by=admin_id,
        reviewed_at=now - timedelta(days=7),
        expires_at=now + timedelta(days=23),
        created_at=now - timedelta(days=8),
        updated_at=now - timedelta(days=2),
    )
    r_rejected_hist = TutorRequest(
        id=demo_uuid("request:p1:rejected_hist"),
        parent_id=p1_id,
        student_id=s_p1_1.id,
        subject_id=9,
        title="[DEMO] Tìm gia sư Lịch sử (tin cần bổ sung lịch)",
        education_level="UpperSecondary",
        teaching_mode=TeachingMode.ONLINE,
        province=None,
        ward=None,
        address=None,
        sessions_per_week=1,
        min_fee=120_000,
        max_fee=150_000,
        requirements="Ôn thi chuyên đề lịch sử Việt Nam hiện đại.",
        status=TutorRequestStatus.REJECTED,
        reject_reason="Vui lòng ghi rõ khung giờ học mong muốn trong tuần.",
        submitted_at=now - timedelta(days=6),
        reviewed_by=admin_id,
        reviewed_at=now - timedelta(days=5),
        created_at=now - timedelta(days=6),
        updated_at=now - timedelta(days=5),
    )
    r_behind_ielts = TutorRequest(
        id=demo_uuid("request:p2:behind_ielts"),
        parent_id=p2_id,
        student_id=s_p2_1.id,
        subject_id=16,
        title="[DEMO] Luyện IELTS mục tiêu 6.5 (đang lệch tiến độ)",
        education_level="UpperSecondary",
        teaching_mode=TeachingMode.ONLINE,
        province=None,
        ward=None,
        address=None,
        sessions_per_week=2,
        min_fee=220_000,
        max_fee=280_000,
        requirements="Tăng kỹ năng Writing Task 2 và Speaking Part 2.",
        status=TutorRequestStatus.HIRED,
        submitted_at=now - timedelta(days=40),
        reviewed_by=admin_id,
        reviewed_at=now - timedelta(days=39),
        expires_at=now - timedelta(days=9),
        created_at=now - timedelta(days=40),
        updated_at=now - timedelta(days=32),
    )
    r_closed_lit = TutorRequest(
        id=demo_uuid("request:p2:closed_lit"),
        parent_id=p2_id,
        student_id=s_p2_1.id,
        subject_id=3,
        title="[DEMO] Ngữ văn 10 (phụ huynh đã đóng tin)",
        education_level="UpperSecondary",
        teaching_mode=TeachingMode.OFFLINE,
        province="TP. Hồ Chí Minh",
        ward="Phường Võ Thị Sáu",
        address="102 Pasteur",
        sessions_per_week=2,
        min_fee=180_000,
        max_fee=240_000,
        requirements="Cải thiện kỹ năng phân tích tác phẩm văn học.",
        status=TutorRequestStatus.CLOSED,
        submitted_at=now - timedelta(days=20),
        reviewed_by=admin_id,
        reviewed_at=now - timedelta(days=19),
        expires_at=now + timedelta(days=11),
        created_at=now - timedelta(days=20),
        updated_at=now - timedelta(days=12),
    )
    r_t2_ended_specs = [
        ("request:p2:ended_t2", p2_id, s_p2_1.id, 4, "[DEMO] Tiếng Anh lớp 10 (P2)"),
        ("request:p3:ended_t2", p3_id, s_p3_1.id, 4, "[DEMO] Tiếng Anh lớp 10 (P3)"),
        ("request:p4:ended_t2", p4_id, s_p4_1.id, 16, "[DEMO] Luyện IELTS lớp 11 (P4)"),
        ("request:p5:ended_t2", p5_id, s_p5_1.id, 3, "[DEMO] Ngữ văn ôn thi THPT (P5)"),
    ]
    t2_extra_requests = [
        TutorRequest(
            id=demo_uuid(key),
            parent_id=pid,
            student_id=sid,
            subject_id=sub_id,
            title=title,
            education_level="UpperSecondary",
            teaching_mode=TeachingMode.ONLINE,
            province=None,
            ward=None,
            address=None,
            sessions_per_week=2,
            min_fee=200_000,
            max_fee=250_000,
            requirements="Kèm sát lộ trình nâng điểm kiểm tra định kỳ.",
            status=TutorRequestStatus.HIRED,
            submitted_at=now - timedelta(days=65),
            reviewed_by=admin_id,
            reviewed_at=now - timedelta(days=64),
            expires_at=now - timedelta(days=34),
            created_at=now - timedelta(days=65),
            updated_at=now - timedelta(days=20),
        )
        for key, pid, sid, sub_id, title in r_t2_ended_specs
    ]
    requests_all = [
        r_hired_math,
        r_recruiting_phys,
        r_expired_chem,
        r_pending_eng,
        r_ended_math8,
        r_hired_prog,
        r_rejected_hist,
        r_behind_ielts,
        r_closed_lit,
        *t2_extra_requests,
    ]
    db.add_all(requests_all)
    db.flush()

    db.add(
        SavedTutorRequest(
            tutor_id=t1_id,
            request_id=r_recruiting_phys.id,
            saved_at=now - timedelta(days=2),
        )
    )

    # 4. Ứng tuyển + Hội thoại chat (APPLY & CHAT)
    app_hired_math = TutorApplication(
        id=demo_uuid("app:hired_math:t1"),
        request_id=r_hired_math.id,
        tutor_id=t1_id,
        profile_id=p_t1_approved.id,
        introduction="Em đã dạy kèm Toán 11 nhiều khóa và sẵn sàng đồng hành cùng em Minh Khang.",
        status=TutorApplicationStatus.HIRED,
        trial_scheduled_at=now - timedelta(days=34),
        trial_note="Dạy thử 60 phút kiểm tra kiến thức hàm số lượng giác.",
        created_at=now - timedelta(days=35),
        updated_at=now - timedelta(days=33),
    )
    app_math_nothired = TutorApplication(
        id=demo_uuid("app:hired_math:t2_nothired"),
        request_id=r_hired_math.id,
        tutor_id=t2_id,
        profile_id=p_t2_approved.id,
        introduction="Em có kinh nghiệm hỗ trợ học sinh THPT chuẩn bị kiểm tra định kỳ.",
        status=TutorApplicationStatus.NOT_HIRED,
        trial_scheduled_at=now - timedelta(days=34),
        trial_note="Buổi thử trao đổi kế hoạch học.",
        decision_reason="Phụ huynh ưu tiên gia sư chuyên khối tự nhiên cho môn Toán.",
        created_at=now - timedelta(days=35),
        updated_at=now - timedelta(days=33),
    )
    app_phys_trial = TutorApplication(
        id=demo_uuid("app:recruiting_phys:t2_trial"),
        request_id=r_recruiting_phys.id,
        tutor_id=t2_id,
        profile_id=p_t2_approved.id,
        introduction="Em có thể hỗ trợ kèm sát bài tập cơ bản và phương pháp học tập trung.",
        status=TutorApplicationStatus.TRIAL_INVITED,
        trial_scheduled_at=now + timedelta(days=2),
        trial_note="Dạy thử tối thứ 4 lúc 19:00 tại nhà.",
        created_at=now - timedelta(days=2),
        updated_at=now - timedelta(days=1),
    )
    app_phys_withdrawn = TutorApplication(
        id=demo_uuid("app:recruiting_phys:t1_withdrawn"),
        request_id=r_recruiting_phys.id,
        tutor_id=t1_id,
        profile_id=p_t1_approved.id,
        introduction="Em xin ứng tuyển lớp Vật lý 11 khu vực Thảo Điền vì gần ký túc xá.",
        status=TutorApplicationStatus.WITHDRAWN,
        created_at=now - timedelta(days=3),
        updated_at=now - timedelta(days=2),
    )
    app_chem_viewed = TutorApplication(
        id=demo_uuid("app:expired_chem:t1_viewed"),
        request_id=r_expired_chem.id,
        tutor_id=t1_id,
        profile_id=p_t1_approved.id,
        introduction="Em nhận kèm trực tuyến môn Hóa cơ bản để em nắm chắc phương trình phản ứng.",
        status=TutorApplicationStatus.VIEWED,
        created_at=now - timedelta(days=20),
        updated_at=now - timedelta(days=18),
    )
    app_chem_pending = TutorApplication(
        id=demo_uuid("app:expired_chem:t2_pending"),
        request_id=r_expired_chem.id,
        tutor_id=t2_id,
        profile_id=p_t2_approved.id,
        introduction="Em có thể sắp xếp lịch tối cuối tuần để kèm trực tuyến cho học sinh.",
        status=TutorApplicationStatus.PENDING,
        created_at=now - timedelta(days=10),
        updated_at=now - timedelta(days=10),
    )
    app_ended_math8 = TutorApplication(
        id=demo_uuid("app:ended_math8:t1"),
        request_id=r_ended_math8.id,
        tutor_id=t1_id,
        profile_id=p_t1_approved.id,
        introduction="Em có giáo án ôn tập Toán lớp 8 theo chuyên đề từ dễ đến nâng cao.",
        status=TutorApplicationStatus.HIRED,
        trial_scheduled_at=now - timedelta(days=73),
        created_at=now - timedelta(days=74),
        updated_at=now - timedelta(days=72),
    )
    app_hired_prog = TutorApplication(
        id=demo_uuid("app:hired_prog:t1"),
        request_id=r_hired_prog.id,
        tutor_id=t1_id,
        profile_id=p_t1_approved.id,
        introduction="Em học ngành Khoa học Máy tính, có thể dạy Python thực hành từng tuần.",
        status=TutorApplicationStatus.HIRED,
        trial_scheduled_at=now - timedelta(days=5),
        created_at=now - timedelta(days=6),
        updated_at=now - timedelta(days=2),
    )
    app_behind_ielts = TutorApplication(
        id=demo_uuid("app:behind_ielts:t2"),
        request_id=r_behind_ielts.id,
        tutor_id=t2_id,
        profile_id=p_t2_approved.id,
        introduction="Em đạt IELTS 7.5 và đã hướng dẫn nhiều học sinh cấp 3 đạt 6.5+.",
        status=TutorApplicationStatus.HIRED,
        trial_scheduled_at=now - timedelta(days=37),
        created_at=now - timedelta(days=38),
        updated_at=now - timedelta(days=35),
    )
    # 4 phiếu Hired cho 4 tin kết thúc của Tutor 2 để đủ 5 đánh giá cho LowRating flag
    t2_rev_apps = [
        TutorApplication(
            id=demo_uuid(app_key),
            request_id=demo_uuid(req_key),
            tutor_id=t2_id,
            profile_id=p_t2_approved.id,
            introduction="Em sẵn sàng kèm 1-1 theo sát lịch học của học sinh.",
            status=TutorApplicationStatus.HIRED,
            trial_scheduled_at=now - timedelta(days=63),
            created_at=now - timedelta(days=64),
            updated_at=now - timedelta(days=62),
        )
        for app_key, req_key in (
            ("app:p2_ended_t2", "request:p2:ended_t2"),
            ("app:p3_ended_t2", "request:p3:ended_t2"),
            ("app:p4_ended_t2", "request:p4:ended_t2"),
            ("app:p5_ended_t2", "request:p5:ended_t2"),
        )
    ]
    applications_all = [
        app_hired_math,
        app_math_nothired,
        app_phys_trial,
        app_phys_withdrawn,
        app_chem_viewed,
        app_chem_pending,
        app_ended_math8,
        app_hired_prog,
        app_behind_ielts,
        *t2_rev_apps,
    ]
    db.add_all(applications_all)
    db.flush()

    conv_configs = [
        (
            "app:hired_math:t1",
            now - timedelta(days=34),
            [
                (
                    p1_id,
                    "Chào em Gia Bảo, tối thứ 3 và thứ 5 tuần sau mình bắt đầu học nhé.",
                    timedelta(days=34, hours=2),
                ),
                (
                    t1_id,
                    "Dạ em chào chị, em đã chuẩn bị tài liệu Toán 11 và sẽ gửi lộ trình học ạ.",
                    timedelta(days=34, hours=1),
                ),
                (
                    p1_id,
                    (
                        "Chị đã xem và đồng ý lộ trình rồi, tuần này em nhớ nhắc "
                        "Khang làm bài tập nhé."
                    ),
                    timedelta(days=20),
                ),
            ],
        ),
        (
            "app:recruiting_phys:t2_trial",
            now - timedelta(days=1),
            [
                (
                    p1_id,
                    "Chị mời em dạy thử môn Vật lý 11 tối thứ 4 lúc 19:00 nhé.",
                    timedelta(days=1, hours=3),
                ),
                (
                    t2_id,
                    "Dạ em xác nhận lịch dạy thử tối thứ 4 lúc 19:00 ạ.",
                    timedelta(days=1, hours=1),
                ),
            ],
        ),
        (
            "app:expired_chem:t1_viewed",
            now - timedelta(days=18),
            [
                (
                    p1_id,
                    "Em có thể dạy thêm vào tối Chủ nhật nếu mình gia hạn tin không?",
                    timedelta(days=18),
                ),
                (t1_id, "Dạ tối Chủ nhật từ 19:30 em rảnh ạ.", timedelta(days=17)),
            ],
        ),
        (
            "app:hired_prog:t1",
            now - timedelta(days=4),
            [
                (
                    t1_id,
                    "Em vừa gửi lộ trình học Python 4 tuần, chị xem giúp em nhé.",
                    timedelta(days=1),
                ),
            ],
        ),
    ]
    for app_key, created_at, msg_specs in conv_configs:
        conv_id = demo_uuid(f"conv:{app_key}")
        db.add(Conversation(id=conv_id, application_id=demo_uuid(app_key), created_at=created_at))
        db.flush()
        for idx, (sender_id, content, delta) in enumerate(msg_specs, start=1):
            db.add(
                Message(
                    id=demo_uuid(f"msg:{app_key}:{idx}"),
                    conversation_id=conv_id,
                    sender_id=sender_id,
                    content=content,
                    sent_at=now - delta,
                )
            )

    # 5. Lộ trình học & Kế hoạch tuần (ROADMAP)
    prev_month = _prev_month_first(today_vn)
    rm_active_start = prev_month + timedelta(days=2)
    rm_active = LearningRoadmap(
        id=demo_uuid("roadmap:active_math"),
        application_id=app_hired_math.id,
        tutor_id=t1_id,
        parent_id=p1_id,
        student_id=s_p1_1.id,
        subject_id=1,
        goal="[DEMO] Nắm vững lượng giác, tổ hợp xác suất và đạt tối thiểu 8.5 điểm Toán học kỳ.",
        schedule_slots=[
            {"dayOfWeek": 2, "startTime": "19:00", "endTime": "20:30"},
            {"dayOfWeek": 5, "startTime": "19:00", "endTime": "20:30"},
        ],
        schedule_note="Học online qua Google Meet hoặc tại nhà khi ôn thi.",
        fee_per_session=220_000,
        start_date=rm_active_start,
        end_date=rm_active_start + timedelta(days=90),
        sessions_generated_through=today_vn + timedelta(days=21),
        status="Active",
        submitted_at=now - timedelta(days=32),
        approved_at=now - timedelta(days=31),
        created_at=now - timedelta(days=32),
        updated_at=now - timedelta(days=1),
    )
    rm_pending = LearningRoadmap(
        id=demo_uuid("roadmap:pending_prog"),
        application_id=app_hired_prog.id,
        tutor_id=t1_id,
        parent_id=p1_id,
        student_id=s_p1_2.id,
        subject_id=22,
        goal="[DEMO] Làm quen cú pháp Python, vòng lặp, hàm và hoàn thành 2 mini project.",
        schedule_slots=[
            {"dayOfWeek": 3, "startTime": "18:30", "endTime": "20:00"},
            {"dayOfWeek": 6, "startTime": "09:00", "endTime": "10:30"},
        ],
        schedule_note="Học trực tuyến kèm chia sẻ màn hình thực hành.",
        fee_per_session=230_000,
        start_date=today_vn + timedelta(days=2),
        end_date=today_vn + timedelta(days=62),
        status="PendingParent",
        submitted_at=now - timedelta(days=1),
        created_at=now - timedelta(days=2),
        updated_at=now - timedelta(days=1),
    )
    rm_ended_start = prev_month - timedelta(days=40)
    rm_ended = LearningRoadmap(
        id=demo_uuid("roadmap:ended_math8"),
        application_id=app_ended_math8.id,
        tutor_id=t1_id,
        parent_id=p1_id,
        student_id=s_p1_2.id,
        subject_id=1,
        goal="[DEMO] Hoàn thành ôn tập chuyên đề hình học phẳng và bất đẳng thức lớp 8.",
        schedule_slots=[{"dayOfWeek": 4, "startTime": "18:00", "endTime": "19:30"}],
        fee_per_session=200_000,
        start_date=rm_ended_start,
        end_date=prev_month + timedelta(days=5),
        status="Ended",
        submitted_at=now - timedelta(days=71),
        approved_at=now - timedelta(days=70),
        ended_at=now - timedelta(days=10),
        created_at=now - timedelta(days=71),
        updated_at=now - timedelta(days=10),
    )
    rm_behind_start = today_vn - timedelta(days=28)
    rm_behind = LearningRoadmap(
        id=demo_uuid("roadmap:behind_ielts"),
        application_id=app_behind_ielts.id,
        tutor_id=t2_id,
        parent_id=p2_id,
        student_id=s_p2_1.id,
        subject_id=16,
        goal="[DEMO] Củng cố IELTS Reading và Writing Task 2 đạt band 6.5 trong 8 tuần.",
        schedule_slots=[{"dayOfWeek": 7, "startTime": "15:00", "endTime": "16:30"}],
        fee_per_session=250_000,
        start_date=rm_behind_start,
        end_date=today_vn + timedelta(days=60),
        status="Active",
        submitted_at=now - timedelta(days=34),
        approved_at=now - timedelta(days=33),
        created_at=now - timedelta(days=34),
        updated_at=now - timedelta(days=3),
    )
    t2_rev_roadmaps = [
        LearningRoadmap(
            id=demo_uuid(rm_key),
            application_id=demo_uuid(app_key),
            tutor_id=t2_id,
            parent_id=pid,
            student_id=sid,
            subject_id=sub_id,
            goal="[DEMO] Hoàn thành mục tiêu nâng cao điểm kiểm tra định kỳ cuối học kỳ.",
            schedule_slots=[{"dayOfWeek": 2, "startTime": "19:30", "endTime": "21:00"}],
            fee_per_session=220_000,
            start_date=rm_ended_start,
            end_date=prev_month + timedelta(days=10),
            status="Ended",
            submitted_at=now - timedelta(days=61),
            approved_at=now - timedelta(days=60),
            ended_at=now - timedelta(days=20),
            created_at=now - timedelta(days=61),
            updated_at=now - timedelta(days=20),
        )
        for rm_key, app_key, pid, sid, sub_id in (
            ("roadmap:t2_rev1", "app:p2_ended_t2", p2_id, s_p2_1.id, 4),
            ("roadmap:t2_rev2", "app:p3_ended_t2", p3_id, s_p3_1.id, 4),
            ("roadmap:t2_rev3", "app:p4_ended_t2", p4_id, s_p4_1.id, 16),
            ("roadmap:t2_rev4", "app:p5_ended_t2", p5_id, s_p5_1.id, 3),
        )
    ]
    db.add_all([rm_active, rm_pending, rm_ended, rm_behind, *t2_rev_roadmaps])
    db.flush()

    db.add_all(
        [
            RoadmapPlanItem(
                id=demo_uuid("plan:math:w1"),
                roadmap_id=rm_active.id,
                week_number=1,
                planned_content="Ôn tập công thức lượng giác và phương trình cơ bản",
                planned_sessions=2,
                is_done=True,
            ),
            RoadmapPlanItem(
                id=demo_uuid("plan:math:w2"),
                roadmap_id=rm_active.id,
                week_number=2,
                planned_content="Dãy số, cấp số cộng và cấp số nhân",
                planned_sessions=2,
                is_done=True,
            ),
            RoadmapPlanItem(
                id=demo_uuid("plan:math:w3"),
                roadmap_id=rm_active.id,
                week_number=3,
                planned_content="Tổ hợp, chỉnh hợp và xác suất cổ điển",
                planned_sessions=2,
                is_done=False,
            ),
            RoadmapPlanItem(
                id=demo_uuid("plan:math:w4"),
                roadmap_id=rm_active.id,
                week_number=4,
                planned_content="Luyện đề tổng hợp giữa học kỳ 1",
                planned_sessions=2,
                is_done=False,
            ),
            RoadmapPlanItem(
                id=demo_uuid("plan:prog:w1"),
                roadmap_id=rm_pending.id,
                week_number=1,
                planned_content="Biến, kiểu dữ liệu, cấu trúc rẽ nhánh if-else",
                planned_sessions=2,
                is_done=False,
            ),
            RoadmapPlanItem(
                id=demo_uuid("plan:prog:w2"),
                roadmap_id=rm_pending.id,
                week_number=2,
                planned_content="Vòng lặp for/while và danh sách trong Python",
                planned_sessions=2,
                is_done=False,
            ),
            RoadmapPlanItem(
                id=demo_uuid("plan:math8:w1"),
                roadmap_id=rm_ended.id,
                week_number=1,
                planned_content="Đường trung bình tam giác và hình bình hành",
                planned_sessions=1,
                is_done=True,
            ),
            RoadmapPlanItem(
                id=demo_uuid("plan:ielts:w1"),
                roadmap_id=rm_behind.id,
                week_number=1,
                planned_content="Chiến lược Skimming/Scanning cho IELTS Reading",
                planned_sessions=1,
                is_done=False,
                behind_alerted_at=now - timedelta(days=2),
            ),
        ]
    )

    # 6. Buổi học & Đề nghị đổi lịch (SESSION)
    prev_m_day1 = prev_month + timedelta(days=4)
    prev_m_day2 = prev_month + timedelta(days=9)
    curr_m_day = max(today_vn.replace(day=1), today_vn - timedelta(days=3))
    if curr_m_day >= today_vn:
        curr_m_day = today_vn - timedelta(days=2)

    sessions = [
        ClassSession(
            id=demo_uuid("session:math:completed_prev_1"),
            roadmap_id=rm_active.id,
            scheduled_start_at=_vn_dt(prev_m_day1, 19, 0),
            scheduled_end_at=_vn_dt(prev_m_day1, 20, 30),
            status="Completed",
            taught_content="[DEMO] Hệ thống hóa công thức lượng giác và bài tập nhận diện góc.",
            homework="Làm 15 bài tập SGK trang 32–34.",
            understanding_level=4,
            tutor_note="Học sinh nắm bài khá nhanh.",
            recorded_at=_vn_dt(prev_m_day1, 20, 40),
            confirmed_at=_vn_dt(prev_m_day1, 21, 15),
            created_at=_vn_dt(prev_m_day1 - timedelta(days=3), 10, 0),
            updated_at=_vn_dt(prev_m_day1, 21, 15),
        ),
        ClassSession(
            id=demo_uuid("session:math:completed_prev_2"),
            roadmap_id=rm_active.id,
            scheduled_start_at=_vn_dt(prev_m_day2, 19, 0),
            scheduled_end_at=_vn_dt(prev_m_day2, 20, 30),
            status="Completed",
            taught_content="[DEMO] Phương trình lượng giác bậc nhất và bậc hai đối với sin/cos.",
            homework="Hoàn thành phiếu bài tập trắc nghiệm tuần 1.",
            understanding_level=5,
            tutor_note="Giải đúng hầu hết bài nâng cao.",
            recorded_at=_vn_dt(prev_m_day2, 20, 45),
            confirmed_at=_vn_dt(prev_m_day2 + timedelta(days=1), 9, 0),
            created_at=_vn_dt(prev_m_day2 - timedelta(days=3), 10, 0),
            updated_at=_vn_dt(prev_m_day2 + timedelta(days=1), 9, 0),
        ),
        ClassSession(
            id=demo_uuid("session:math:completed_curr_1"),
            roadmap_id=rm_active.id,
            scheduled_start_at=_vn_dt(curr_m_day, 19, 0),
            scheduled_end_at=_vn_dt(curr_m_day, 20, 30),
            status="Completed",
            taught_content="[DEMO] Quy tắc đếm, hoán vị và chỉnh hợp qua ví dụ thực tế.",
            homework="Luyện 10 bài toán đếm có điều kiện.",
            understanding_level=4,
            recorded_at=_vn_dt(curr_m_day, 20, 35),
            confirmed_at=_vn_dt(curr_m_day + timedelta(days=1), 8, 30),
            created_at=_vn_dt(curr_m_day - timedelta(days=4), 10, 0),
            updated_at=_vn_dt(curr_m_day + timedelta(days=1), 8, 30),
        ),
        ClassSession(
            id=demo_uuid("session:math:pending_confirm"),
            roadmap_id=rm_active.id,
            scheduled_start_at=_vn_dt(today_vn - timedelta(days=1), 19, 0),
            scheduled_end_at=_vn_dt(today_vn - timedelta(days=1), 20, 30),
            status="PendingConfirm",
            taught_content="[DEMO] Tổ hợp và bài toán xác suất rút thẻ ngẫu nhiên.",
            homework="Ôn tập chuyên đề xác suất chuẩn bị kiểm tra.",
            understanding_level=4,
            tutor_note="Cần đọc kỹ đề trước khi chọn tổ hợp hay chỉnh hợp.",
            recorded_at=now - timedelta(hours=12),
            created_at=now - timedelta(days=7),
            updated_at=now - timedelta(hours=12),
        ),
        ClassSession(
            id=demo_uuid("session:math:disputed"),
            roadmap_id=rm_active.id,
            scheduled_start_at=_vn_dt(today_vn - timedelta(days=5), 19, 0),
            scheduled_end_at=_vn_dt(today_vn - timedelta(days=5), 20, 30),
            status="Disputed",
            taught_content="[DEMO] Bổ trợ cấp số nhân lùi vô hạn và bài tập ôn tập.",
            homework="Làm bài số 4 phần tự luận.",
            understanding_level=3,
            dispute_reason="Hôm đó học kết thúc sớm 20 phút do mất mạng, nhờ gia sư xác nhận lại.",
            recorded_at=_vn_dt(today_vn - timedelta(days=5), 20, 40),
            created_at=now - timedelta(days=12),
            updated_at=now - timedelta(days=4),
        ),
        ClassSession(
            id=demo_uuid("session:math:scheduled_next"),
            roadmap_id=rm_active.id,
            scheduled_start_at=_vn_dt(today_vn + timedelta(days=2), 19, 0),
            scheduled_end_at=_vn_dt(today_vn + timedelta(days=2), 20, 30),
            status="Scheduled",
            created_at=now - timedelta(days=5),
            updated_at=now - timedelta(days=5),
        ),
        ClassSession(
            id=demo_uuid("session:math:cancelled"),
            roadmap_id=rm_active.id,
            scheduled_start_at=_vn_dt(today_vn - timedelta(days=10), 19, 0),
            scheduled_end_at=_vn_dt(today_vn - timedelta(days=10), 20, 30),
            status="Cancelled",
            created_at=now - timedelta(days=15),
            updated_at=now - timedelta(days=11),
        ),
        ClassSession(
            id=demo_uuid("session:math8:completed_1"),
            roadmap_id=rm_ended.id,
            scheduled_start_at=_vn_dt(prev_m_day1, 18, 0),
            scheduled_end_at=_vn_dt(prev_m_day1, 19, 30),
            status="Completed",
            taught_content="[DEMO] Tính chất đường trung bình và ứng dụng chứng minh song song.",
            understanding_level=5,
            recorded_at=_vn_dt(prev_m_day1, 19, 35),
            confirmed_at=_vn_dt(prev_m_day1, 20, 0),
            created_at=_vn_dt(prev_m_day1 - timedelta(days=5), 10, 0),
            updated_at=_vn_dt(prev_m_day1, 20, 0),
        ),
        ClassSession(
            id=demo_uuid("session:math8:completed_2"),
            roadmap_id=rm_ended.id,
            scheduled_start_at=_vn_dt(prev_m_day2, 18, 0),
            scheduled_end_at=_vn_dt(prev_m_day2, 19, 30),
            status="Completed",
            taught_content="[DEMO] Tổng kết chuyên đề hình bình hành và bất đẳng thức.",
            understanding_level=5,
            recorded_at=_vn_dt(prev_m_day2, 19, 35),
            confirmed_at=_vn_dt(prev_m_day2, 20, 0),
            created_at=_vn_dt(prev_m_day2 - timedelta(days=5), 10, 0),
            updated_at=_vn_dt(prev_m_day2, 20, 0),
        ),
        ClassSession(
            id=demo_uuid("session:ielts:completed_1"),
            roadmap_id=rm_behind.id,
            scheduled_start_at=_vn_dt(prev_m_day1, 15, 0),
            scheduled_end_at=_vn_dt(prev_m_day1, 16, 30),
            status="Completed",
            taught_content="[DEMO] Chiến lược làm IELTS Reading True/False/Not Given.",
            understanding_level=4,
            recorded_at=_vn_dt(prev_m_day1, 16, 40),
            confirmed_at=_vn_dt(prev_m_day1, 18, 0),
            created_at=_vn_dt(prev_m_day1 - timedelta(days=5), 10, 0),
            updated_at=_vn_dt(prev_m_day1, 18, 0),
        ),
        ClassSession(
            id=demo_uuid("session:ielts:scheduled_overdue"),
            roadmap_id=rm_behind.id,
            scheduled_start_at=_vn_dt(today_vn + timedelta(days=4), 15, 0),
            scheduled_end_at=_vn_dt(today_vn + timedelta(days=4), 16, 30),
            status="Scheduled",
            created_at=now - timedelta(days=3),
            updated_at=now - timedelta(days=3),
        ),
        *[
            ClassSession(
                id=demo_uuid(sess_key),
                roadmap_id=demo_uuid(rm_key),
                scheduled_start_at=_vn_dt(prev_m_day1, 19, 30),
                scheduled_end_at=_vn_dt(prev_m_day1, 21, 0),
                status="Completed",
                taught_content="[DEMO] Buổi dạy trọng tâm ôn luyện kiến thức chuẩn bị thi.",
                understanding_level=4,
                recorded_at=_vn_dt(prev_m_day1, 21, 10),
                confirmed_at=_vn_dt(prev_m_day1, 21, 30),
                created_at=_vn_dt(prev_m_day1 - timedelta(days=5), 10, 0),
                updated_at=_vn_dt(prev_m_day1, 21, 30),
            )
            for sess_key, rm_key in (
                ("session:t2_rev1:c1", "roadmap:t2_rev1"),
                ("session:t2_rev2:c1", "roadmap:t2_rev2"),
                ("session:t2_rev3:c1", "roadmap:t2_rev3"),
                ("session:t2_rev4:c1", "roadmap:t2_rev4"),
            )
        ],
    ]
    db.add_all(sessions)
    db.flush()

    db.add(
        RescheduleRequest(
            id=demo_uuid("resched:math:pending"),
            session_id=demo_uuid("session:math:scheduled_next"),
            requested_by=p1_id,
            proposed_start_at=_vn_dt(today_vn + timedelta(days=3), 19, 30),
            proposed_end_at=_vn_dt(today_vn + timedelta(days=3), 21, 0),
            reason="Em Khang có lịch kiểm tra đội tuyển nên xin dời sang tối hôm sau.",
            status="Pending",
            created_at=now - timedelta(hours=4),
        )
    )

    # 7. Bài kiểm tra & Báo cáo tiến độ (PROGRESS)
    assessments = [
        Assessment(
            id=demo_uuid("assess:math:1"),
            roadmap_id=rm_active.id,
            title="[DEMO] Kiểm tra lượng giác 45 phút",
            test_date=rm_active_start + timedelta(days=7),
            score=Decimal("7.00"),
            target_score=Decimal("8.00"),
            note="Cẩn thận hơn khi xét điều kiện nghiệm.",
            created_at=now - timedelta(days=20),
            updated_at=now - timedelta(days=20),
        ),
        Assessment(
            id=demo_uuid("assess:math:2"),
            roadmap_id=rm_active.id,
            title="[DEMO] Kiểm tra dãy số và cấp số",
            test_date=rm_active_start + timedelta(days=15),
            score=Decimal("8.25"),
            target_score=Decimal("8.50"),
            note="Tiến bộ rõ rệt ở bài chứng minh quy nạp.",
            created_at=now - timedelta(days=12),
            updated_at=now - timedelta(days=12),
        ),
        Assessment(
            id=demo_uuid("assess:math:3"),
            roadmap_id=rm_active.id,
            title="[DEMO] Đề tổng hợp xác suất giữa kỳ",
            test_date=max(rm_active_start + timedelta(days=20), today_vn - timedelta(days=2)),
            score=Decimal("9.00"),
            target_score=Decimal("9.00"),
            note="Đạt mục tiêu đề ra.",
            created_at=now - timedelta(days=2),
            updated_at=now - timedelta(days=2),
        ),
    ]
    db.add_all(assessments)

    rep_end_1 = max(rm_active_start + timedelta(days=6), today_vn - timedelta(days=8))
    rep_start_1 = max(rm_active_start, rep_end_1 - timedelta(days=6))
    rep_end_2 = max(rep_end_1 + timedelta(days=1), today_vn - timedelta(days=1))
    rep_start_2 = max(rm_active_start, rep_end_2 - timedelta(days=6))
    reports = [
        ProgressReport(
            id=demo_uuid("report:math:w1"),
            roadmap_id=rm_active.id,
            period_start=rep_start_1,
            period_end=rep_end_1,
            sessions_completed=2,
            plan_completion_percent=Decimal("25.00"),
            average_score=Decimal("7.63"),
            is_behind_schedule=False,
            tutor_comment=None,
            is_auto=True,
            generated_at=now - timedelta(days=7),
        ),
        ProgressReport(
            id=demo_uuid("report:math:w2"),
            roadmap_id=rm_active.id,
            period_start=rep_start_2,
            period_end=rep_end_2,
            sessions_completed=1,
            plan_completion_percent=Decimal("50.00"),
            average_score=Decimal("9.00"),
            is_behind_schedule=False,
            tutor_comment="Học sinh giữ nhịp ổn định, đạt 9.0 điểm bài kiểm tra giữa kỳ.",
            is_auto=False,
            generated_at=now - timedelta(days=1),
        ),
    ]
    db.add_all(reports)

    # 8. Học phí & Thanh toán (TUITION) — period_month luôn ngày 1, due_date > period_month
    prev_month_2 = (prev_month - timedelta(days=1)).replace(day=1)
    completed = sum(
        session.roadmap_id == rm_active.id
        and session.status == "Completed"
        and session.scheduled_start_at.astimezone(VIETNAM_TIMEZONE).date().replace(day=1)
        == prev_month
        for session in sessions
    )
    inv_curr_unpaid = TuitionInvoice(
        id=demo_uuid("invoice:math:curr_unpaid"),
        roadmap_id=rm_active.id,
        period_month=prev_month,
        session_count=completed,
        amount=rm_active.fee_per_session * completed,
        due_date=today_vn.replace(day=7),
        status="Unpaid",
        created_at=now - timedelta(days=3),
        updated_at=now - timedelta(days=3),
    )
    inv_prev_paid_unconfirmed = TuitionInvoice(
        id=demo_uuid("invoice:math:prev_paid_unconfirmed"),
        roadmap_id=rm_active.id,
        period_month=prev_month_2,
        session_count=2,
        amount=440_000,
        due_date=prev_month.replace(day=7),
        status="Paid",
        created_at=now - timedelta(days=33),
        updated_at=now - timedelta(days=1),
    )
    inv_overdue = TuitionInvoice(
        id=demo_uuid("invoice:ielts:overdue"),
        roadmap_id=rm_behind.id,
        period_month=prev_month,
        session_count=1,
        amount=250_000,
        due_date=max(prev_month + timedelta(days=6), today_vn - timedelta(days=5)),
        status="Overdue",
        created_at=now - timedelta(days=12),
        updated_at=now - timedelta(days=4),
    )
    inv_ended_confirmed = TuitionInvoice(
        id=demo_uuid("invoice:math8:ended_confirmed"),
        roadmap_id=rm_ended.id,
        period_month=prev_month,
        session_count=2,
        amount=400_000,
        due_date=max(prev_month + timedelta(days=6), today_vn + timedelta(days=1)),
        status="Paid",
        created_at=now - timedelta(days=15),
        updated_at=now - timedelta(days=10),
    )
    if not prepare_tuition:
        db.add(inv_curr_unpaid)
    db.add_all([inv_prev_paid_unconfirmed, inv_overdue, inv_ended_confirmed])
    db.flush()

    db.add_all(
        [
            Payment(
                id=demo_uuid("payment:math:unconfirmed"),
                invoice_id=inv_prev_paid_unconfirmed.id,
                amount=440_000,
                method="BankTransfer",
                transaction_code="DEMO-VCB-889901",
                recorded_by=p1_id,
                paid_at=now - timedelta(days=1),
                confirmed_by_tutor_at=None,
            ),
            Payment(
                id=demo_uuid("payment:math8:confirmed"),
                invoice_id=inv_ended_confirmed.id,
                amount=400_000,
                method="Cash",
                transaction_code=None,
                recorded_by=p1_id,
                paid_at=now - timedelta(days=11),
                confirmed_by_tutor_at=now - timedelta(days=10),
            ),
        ]
    )

    # 9. Đánh giá hai chiều & Cờ cảnh báo uy tín (REVIEW)
    reviews = [
        Review(
            id=demo_uuid("review:math8:p1_to_t1"),
            roadmap_id=rm_ended.id,
            reviewer_id=p1_id,
            reviewee_id=t1_id,
            stars=5,
            comment="[DEMO] Gia sư giảng rất dễ hiểu, bám sát tiến độ của cháu Bảo Ngọc.",
            reply="Em cảm ơn chị Lan Anh, chúc Bảo Ngọc tiếp tục học tốt môn Toán ạ.",
            replied_at=now - timedelta(days=9),
            created_at=now - timedelta(days=10),
        ),
        Review(
            id=demo_uuid("review:math8:t1_to_p1"),
            roadmap_id=rm_ended.id,
            reviewer_id=t1_id,
            reviewee_id=p1_id,
            stars=5,
            comment="[DEMO] Phụ huynh phối hợp rất tốt, học sinh chuẩn bị bài đầy đủ.",
            created_at=now - timedelta(days=9),
        ),
        Review(
            id=demo_uuid("review:math:p1_to_t1"),
            roadmap_id=rm_active.id,
            reviewer_id=p1_id,
            reviewee_id=t1_id,
            stars=5,
            comment="[DEMO] Cháu Khang tiến bộ rõ rệt sau bài kiểm tra gần nhất.",
            created_at=now - timedelta(days=2),
        ),
        # 5 đánh giá cho Tutor 2 (gồm 2/5 đánh giá 1 sao = 40% -> gắn cờ LowRating)
        Review(
            id=demo_uuid("review:t2_r1:p1"),
            roadmap_id=rm_behind.id,
            reviewer_id=p2_id,
            reviewee_id=t2_id,
            stars=1,
            comment="[DEMO] Lịch học bị chậm so với kế hoạch tuần đã cam kết.",
            created_at=now - timedelta(days=6),
        ),
        Review(
            id=demo_uuid("review:t2_r2:p2"),
            roadmap_id=demo_uuid("roadmap:t2_rev1"),
            reviewer_id=p2_id,
            reviewee_id=t2_id,
            stars=1,
            comment="[DEMO] Chuẩn bị tài liệu chưa kịp thời trước buổi dạy.",
            created_at=now - timedelta(days=5),
        ),
        Review(
            id=demo_uuid("review:t2_r3:p3"),
            roadmap_id=demo_uuid("roadmap:t2_rev2"),
            reviewer_id=p3_id,
            reviewee_id=t2_id,
            stars=4,
            comment="[DEMO] Phát âm rõ ràng, nhiệt tình sửa bài viết.",
            created_at=now - timedelta(days=14),
        ),
        Review(
            id=demo_uuid("review:t2_r4:p4"),
            roadmap_id=demo_uuid("roadmap:t2_rev3"),
            reviewer_id=p4_id,
            reviewee_id=t2_id,
            stars=4,
            comment="[DEMO] Hỗ trợ tài liệu IELTS Writing khá sát đề.",
            created_at=now - timedelta(days=12),
        ),
        Review(
            id=demo_uuid("review:t2_r5:p5"),
            roadmap_id=demo_uuid("roadmap:t2_rev4"),
            reviewer_id=p5_id,
            reviewee_id=t2_id,
            stars=5,
            comment="[DEMO] Hướng dẫn lập dàn ý Ngữ văn chi tiết.",
            created_at=now - timedelta(days=11),
        ),
    ]
    db.add_all(reviews)

    db.add(
        ReputationFlag(
            id=demo_uuid("flag:t2:low_rating"),
            tutor_id=t2_id,
            kind=ReputationFlagKind.LOW_RATING,
            reason="2/5 đánh giá 1 sao (40,0%)",
            report_id=None,
            created_at=now - timedelta(days=5),
        )
    )

    # 10. Báo cáo vi phạm & Chế tài (VIOLATION)
    rep_submitted = ViolationReport(
        id=demo_uuid("report:submitted:t1_vs_p1"),
        reporter_id=t1_id,
        reported_user_id=p1_id,
        application_id=app_chem_viewed.id,
        category=ViolationCategory.PAYMENT,
        description=(
            "[DEMO] Đối chiếu lịch hẹn và xác nhận thời lượng buổi dạy phát sinh trước khi gia hạn."
        ),
        status=ViolationReportStatus.SUBMITTED,
        created_at=now - timedelta(days=1),
        updated_at=now - timedelta(days=1),
    )
    rep_need_evidence = ViolationReport(
        id=demo_uuid("report:need_evidence:p2_vs_t2"),
        reporter_id=p2_id,
        reported_user_id=t2_id,
        application_id=app_behind_ielts.id,
        category=ViolationCategory.NO_SHOW,
        description="[DEMO] Gia sư báo dời buổi học sát giờ nhưng chưa gửi minh chứng lịch thi.",
        status=ViolationReportStatus.NEED_MORE_EVIDENCE,
        evidence_request="Vui lòng tải lên ảnh chụp tin nhắn trao đổi lịch học.",
        handled_by=admin_id,
        created_at=now - timedelta(days=4),
        updated_at=now - timedelta(days=3),
    )
    rep_resolved = ViolationReport(
        id=demo_uuid("report:resolved:p3_vs_t2"),
        reporter_id=p3_id,
        reported_user_id=t2_id,
        application_id=demo_uuid("app:p3_ended_t2"),
        category=ViolationCategory.OTHER,
        description="[DEMO] Chậm gửi báo cáo tổng kết cuối khóa quá 3 ngày so với hẹn.",
        status=ViolationReportStatus.RESOLVED,
        resolution="Đã nhắc nhở gia sư hoàn tất bàn giao tài liệu đúng hạn.",
        handled_by=admin_id,
        resolved_at=now - timedelta(days=8),
        created_at=now - timedelta(days=10),
        updated_at=now - timedelta(days=8),
    )
    db.add_all([rep_submitted, rep_need_evidence, rep_resolved])
    db.flush()

    db.add(
        ViolationEvidence(
            id=demo_uuid("evid:report:submitted"),
            report_id=rep_submitted.id,
            file_ref=f"demo/violations/{rep_submitted.id}/doi-chieu.png",
            file_name="doi-chieu-buoi-hoc.png",
            created_at=now - timedelta(days=1),
        )
    )
    db.add(
        AccountSanction(
            id=demo_uuid("sanction:resolved:t2"),
            user_id=t2_id,
            report_id=rep_resolved.id,
            type=SanctionType.WARNING,
            locked_until=None,
            reason="[DEMO] Cảnh cáo do trễ hạn gửi báo cáo tổng kết cuối khóa.",
            created_by=admin_id,
            created_at=now - timedelta(days=8),
        )
    )

    # Cập nhật điểm uy tín khớp với công thức BR/D30
    t1_tutor.reputation_score = compute_reputation_score(
        average_stars=Decimal("5.00"),
        review_count=2,
        completed_sessions=5,
        cancelled_sessions=1,
        resolved_violations=0,
    )
    t1_tutor.reputation_calculated_at = now - timedelta(hours=6)

    t2_tutor.reputation_score = compute_reputation_score(
        average_stars=Decimal("3.00"),
        review_count=5,
        completed_sessions=5,
        cancelled_sessions=0,
        resolved_violations=1,
    )
    t2_tutor.reputation_calculated_at = now - timedelta(hours=6)

    p1_parent = db.get(Parent, p1_id)
    assert p1_parent is not None
    p1_parent.reputation_score = compute_reputation_score(
        average_stars=Decimal("5.00"),
        review_count=1,
        completed_sessions=5,
        cancelled_sessions=1,
        resolved_violations=0,
    )
    p1_parent.reputation_calculated_at = now - timedelta(hours=6)

    # 11. Thông báo (NOTI) cho 3 vai trò
    notif_specs = [
        (
            admin_id,
            NotificationType.MODERATION_QUEUE,
            "Hồ sơ gia sư chờ duyệt",
            "Có 2 hồ sơ gia sư mới cần duyệt.",
            "/admin/tutor-profiles",
            False,
            2,
        ),
        (
            admin_id,
            NotificationType.MODERATION_QUEUE,
            "Tin tìm gia sư chờ duyệt",
            "Có tin tìm gia sư Tiếng Anh lớp 8 chờ duyệt.",
            "/admin/jobs",
            False,
            3,
        ),
        (
            admin_id,
            NotificationType.VIOLATION,
            "Có cờ cảnh báo uy tín mới",
            "Gia sư Lê Thảo Vy vừa bị gắn cờ 2/5 đánh giá 1 sao.",
            "/admin/violations?view=flags",
            False,
            5,
        ),
        (
            admin_id,
            NotificationType.MODERATION_QUEUE,
            "Yêu cầu xác thực sinh viên mới",
            "Gia sư Lê Thảo Vy gửi lại minh chứng thẻ sinh viên.",
            "/admin/student-verifications",
            True,
            20,
        ),
        (
            t1_id,
            NotificationType.ROADMAP,
            "Lộ trình Toán 11 đang hoạt động",
            "Phụ huynh Phạm Lan Anh đã đồng ý lộ trình học.",
            f"/tutor/roadmaps/{rm_active.id}",
            True,
            72,
        ),
        (
            t1_id,
            NotificationType.SESSION,
            "Đề nghị đổi lịch buổi học",
            "Phụ huynh đề nghị dời buổi Toán 11 sắp tới.",
            f"/tutor/roadmaps/{rm_active.id}?tab=sessions",
            False,
            4,
        ),
        (
            t1_id,
            NotificationType.TUITION,
            "Phụ huynh đã ghi nhận thanh toán",
            "Kỳ học phí 440.000 đ đang chờ bạn xác nhận đã nhận tiền.",
            "/tutor/tuition",
            False,
            6,
        ),
        (
            t1_id,
            NotificationType.ROADMAP,
            "Bạn có đánh giá mới",
            "Phụ huynh gửi đánh giá 5 sao cho lộ trình Toán 11.",
            f"/tutor/roadmaps/{rm_active.id}",
            True,
            48,
        ),
        (
            p1_id,
            NotificationType.SESSION,
            "Gia sư đã ghi nhận buổi học",
            "Vui lòng kiểm tra và xác nhận buổi học Toán 11.",
            f"/parent/roadmaps/{rm_active.id}?tab=sessions",
            False,
            12,
        ),
        (
            p1_id,
            NotificationType.ROADMAP,
            "Cập nhật lộ trình học",
            "Gia sư vừa gửi lộ trình Lập trình Python chờ bạn duyệt.",
            f"/parent/roadmaps/{rm_pending.id}",
            False,
            24,
        ),
        (
            p1_id,
            NotificationType.TUITION,
            "Có kỳ học phí mới",
            f"Kỳ học phí Toán 11 {format_vnd(inv_curr_unpaid.amount)} đang chờ thanh toán.",
            "/parent/payments",
            False,
            36,
        ),
        (
            p1_id,
            NotificationType.REQUEST_EXPIRY,
            "Tin tìm gia sư đã đủ 30 ngày",
            "Tin Hóa học lớp 8 đã đủ 30 ngày, bạn có thể gia hạn.",
            "/parent/jobs?status=Recruiting",
            True,
            48,
        ),
    ]
    if prepare_tuition:
        # Worker tự gửi thông báo khi tạo kỳ thật trong kịch bản demo.
        notif_specs = [spec for spec in notif_specs if spec[4] != "/parent/payments"]
    for idx, (rid, ntype, title, msg, link, is_read, hours_ago) in enumerate(notif_specs, start=1):
        db.add(
            Notification(
                id=demo_uuid(f"notif:{idx}"),
                recipient_id=rid,
                type=ntype,
                title=title,
                message=msg,
                link=link,
                is_read=is_read,
                created_at=now - timedelta(hours=hours_ago),
            )
        )

    for uid, ntype, enabled in (
        (t1_id, NotificationType.SESSION, True),
        (t1_id, NotificationType.TUITION, True),
        (p1_id, NotificationType.PROGRESS, True),
    ):
        if db.get(NotificationPreference, (uid, ntype)) is None:
            db.add(NotificationPreference(user_id=uid, type=ntype, email_enabled=enabled))

    # 12. AuditLog đầy đủ cho Dashboard & truy vết NFR-04
    audit_specs = [
        (admin_id, "TutorProfile", p_t1_approved.id, "Approve", "PendingReview", "Approved", 39),
        (
            admin_id,
            "TutorRequest",
            r_recruiting_phys.id,
            "Approve",
            "PendingReview",
            "Recruiting",
            3,
        ),
        (admin_id, "TutorRequest", r_hired_math.id, "Approve", "PendingReview", "Recruiting", 35),
        (p1_id, "TutorRequest", r_hired_math.id, "Hire", "Recruiting", "Hired", 33),
        (p2_id, "TutorRequest", r_closed_lit.id, "Close", "Recruiting", "Closed", 12),
        (t1_id, "TutorApplication", app_hired_math.id, "Apply", None, "Pending", 35),
        (p1_id, "TutorApplication", app_hired_math.id, "InviteTrial", "Viewed", "TrialInvited", 34),
        (p1_id, "TutorApplication", app_hired_math.id, "Hire", "TrialInvited", "Hired", 33),
        (p1_id, "LearningRoadmap", rm_active.id, "Approve", "PendingParent", "Active", 31),
        (p1_id, "LearningRoadmap", rm_ended.id, "End", "Active", "Ended", 10),
        (
            p1_id,
            "ClassSession",
            demo_uuid("session:math:completed_curr_1"),
            "Confirm",
            "PendingConfirm",
            "Completed",
            2,
        ),
        (
            p1_id,
            "TuitionInvoice",
            inv_prev_paid_unconfirmed.id,
            "RecordPayment",
            "Unpaid",
            "Paid",
            1,
        ),
        (t1_id, "TuitionInvoice", inv_ended_confirmed.id, "ConfirmPayment", "Paid", "Paid", 10),
        (p1_id, "Review", demo_uuid("review:math:p1_to_t1"), "Create", None, "5Stars", 2),
        (admin_id, "ViolationReport", rep_resolved.id, "Resolve", "Submitted", "Resolved", 8),
        (admin_id, "ReputationFlag", demo_uuid("flag:t2:low_rating"), "Flag", None, "Open", 5),
        (p1_id, "TutorRequest", r_pending_eng.id, "Create", None, "PendingReview", 0),
        (t1_id, "LearningRoadmap", rm_pending.id, "Submit", "Draft", "PendingParent", 1),
        (p1_id, "TutorApplication", app_phys_trial.id, "InviteTrial", "Viewed", "TrialInvited", 1),
        (t1_id, "ViolationReport", rep_submitted.id, "Create", None, "Submitted", 1),
    ]
    for idx, (actor, entity, eid, action, f_status, t_status, days_ago) in enumerate(
        audit_specs, start=1
    ):
        db.add(
            AuditLog(
                id=demo_uuid(f"audit:{idx}"),
                actor_id=actor,
                entity=entity,
                entity_id=eid,
                action=action,
                from_status=f_status,
                to_status=t_status,
                created_at=now - timedelta(days=days_ago),
            )
        )

    db.commit()
    return DemoSeedSummary(
        users_linked=len(users),
        tutor_profiles=len(profiles),
        tutor_requests=len(requests_all),
        applications=len(applications_all),
        conversations=len(conv_configs),
        roadmaps=4 + len(t2_rev_roadmaps),
        sessions=len(sessions),
        assessments=len(assessments),
        progress_reports=len(reports),
        tuition_invoices=3 if prepare_tuition else 4,
        reviews=len(reviews),
        reputation_flags=1,
        violation_reports=3,
        notifications=len(notif_specs),
    )
