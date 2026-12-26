from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    ARRAY,
    JSON,
    Boolean,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.core.wards import normalize_ward
from app.db.base import Base

TextArray = ARRAY(Text).with_variant(JSON(), "sqlite")


class Role(Base):
    __tablename__ = "roles"
    __table_args__ = (Index("ix_roles_name", "name", unique=True),)

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    users: Mapped[list["User"]] = relationship(back_populates="role")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        Index("ix_users_auth_user_id", "auth_user_id", unique=True),
        Index("ix_users_login_identifier", "login_identifier", unique=True),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    # FK auth.users.id được Alembic 0002 tạo; không khai báo ORM vì app không sở hữu schema auth.
    auth_user_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    role_id: Mapped[int] = mapped_column(
        SmallInteger,
        ForeignKey("roles.id", name="fk_users_roles_role_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    full_name: Mapped[str] = mapped_column(Text, nullable=False)
    login_identifier: Mapped[str] = mapped_column(Text, nullable=False)
    credential_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    token_version: Mapped[int] = mapped_column(nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    role: Mapped[Role] = relationship(back_populates="users")
    tutor: Mapped["Tutor | None"] = relationship(back_populates="user", uselist=False)
    parent: Mapped["Parent | None"] = relationship(back_populates="user", uselist=False)


class Tutor(Base):
    __tablename__ = "tutors"

    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", name="fk_tutors_users_user_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    phone: Mapped[str] = mapped_column(Text, nullable=False)
    verification_status: Mapped[str] = mapped_column(
        Text, nullable=False, default="Unverified", server_default="Unverified"
    )
    avatar_file_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    reputation_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    reputation_calculated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    user: Mapped[User] = relationship(back_populates="tutor")


class Parent(Base):
    __tablename__ = "parents"

    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", name="fk_parents_users_user_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    phone: Mapped[str] = mapped_column(Text, nullable=False)
    reputation_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    reputation_calculated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    user: Mapped[User] = relationship(back_populates="parent")


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (
        UniqueConstraint("parent_id", "id", name="uq_students_parent_id_id"),
        Index("ix_students_parent_created", "parent_id", "created_at", "id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    parent_id: Mapped[UUID] = mapped_column(
        ForeignKey("parents.user_id", name="fk_students_parent_id", ondelete="RESTRICT")
    )
    full_name: Mapped[str] = mapped_column(Text)
    grade_level: Mapped[int] = mapped_column(SmallInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Subject(Base):
    __tablename__ = "subjects"
    __table_args__ = (
        Index("ix_subjects_name", "name", unique=True),
        Index("ix_subjects_code", "code", unique=True),
    )

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    code: Mapped[str] = mapped_column(
        Text, Computed("'SUB-' || CAST(id AS VARCHAR(6))", persisted=True)
    )


class TutorRequest(Base):
    __tablename__ = "tutor_requests"
    __table_args__ = (
        ForeignKeyConstraint(
            ["parent_id", "student_id"],
            ["students.parent_id", "students.id"],
            name="fk_tutor_requests_parent_student",
            ondelete="RESTRICT",
        ),
        Index("ix_tutor_requests_parent_updated", "parent_id", "updated_at", "id"),
        Index("ix_tutor_requests_student_id", "student_id"),
        Index("ix_tutor_requests_subject_id", "subject_id"),
        Index("ix_tutor_requests_parent_student", "parent_id", "student_id"),
        Index("ix_tutor_requests_reviewed_by", "reviewed_by"),
        Index("ix_tutor_requests_status_submitted", "status", "submitted_at"),
        Index("ix_tutor_requests_status_reviewed", "status", "reviewed_at", "id"),
        Index("ix_tutor_requests_created_at", "created_at"),
        Index(
            "ix_tutor_requests_recruiting_filters",
            "subject_id",
            "province",
            "teaching_mode",
            "reviewed_at",
            "id",
            postgresql_where=text("status = 'Recruiting'"),
            sqlite_where=text("status = 'Recruiting'"),
        ),
        Index(
            "ix_tutor_requests_recruiting_expiry_remind",
            "expires_at",
            "id",
            postgresql_where=text("status = 'Recruiting' AND expiry_reminded_at IS NULL"),
            sqlite_where=text("status = 'Recruiting' AND expiry_reminded_at IS NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    parent_id: Mapped[UUID] = mapped_column(
        ForeignKey("parents.user_id", name="fk_tutor_requests_parent_id", ondelete="RESTRICT")
    )
    student_id: Mapped[UUID] = mapped_column(Uuid)
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", name="fk_tutor_requests_subject_id", ondelete="RESTRICT")
    )
    title: Mapped[str | None] = mapped_column(Text)
    education_level: Mapped[str] = mapped_column(Text)
    teaching_mode: Mapped[str] = mapped_column(Text)
    province: Mapped[str | None] = mapped_column(Text)
    ward: Mapped[str | None] = mapped_column(Text)
    ward_key: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    sessions_per_week: Mapped[int] = mapped_column(SmallInteger)
    min_fee: Mapped[int] = mapped_column(Integer)
    max_fee: Mapped[int] = mapped_column(Integer)
    requirements: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="PendingReview")
    reject_reason: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expiry_reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    reviewed_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", name="fk_tutor_requests_reviewed_by", ondelete="RESTRICT")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    student: Mapped[Student] = relationship()
    subject: Mapped[Subject] = relationship()
    parent: Mapped[Parent] = relationship(foreign_keys=[parent_id], overlaps="student")
    reviewer: Mapped[User | None] = relationship(foreign_keys=[reviewed_by])

    @validates("ward")
    def set_ward_key(self, key: str, value: str | None) -> str | None:
        self.ward_key = normalize_ward(value)
        return value


class SavedTutorRequest(Base):
    __tablename__ = "saved_tutor_requests"
    __table_args__ = (
        Index("ix_saved_tutor_requests_tutor_saved", "tutor_id", "saved_at", "request_id"),
        Index("ix_saved_tutor_requests_request_id", "request_id"),
    )

    tutor_id: Mapped[UUID] = mapped_column(
        ForeignKey("tutors.user_id", name="fk_saved_tutor_requests_tutor_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    request_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "tutor_requests.id", name="fk_saved_tutor_requests_request_id", ondelete="RESTRICT"
        ),
        primary_key=True,
    )
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    request: Mapped[TutorRequest] = relationship()


class TutorApplication(Base):
    __tablename__ = "tutor_applications"
    __table_args__ = (
        Index("ix_tutor_applications_request_status", "request_id", "status"),
        Index("ix_tutor_applications_tutor_status", "tutor_id", "status"),
        Index("ix_tutor_applications_tutor_updated", "tutor_id", "updated_at", "id"),
        Index("ix_tutor_applications_request_created", "request_id", "created_at", "id"),
        Index("ix_tutor_applications_profile_id", "profile_id"),
        CheckConstraint(
            "length(trim(introduction)) BETWEEN 1 AND 1000",
            name="ck_tutor_applications_introduction",
        ),
        CheckConstraint(
            "trial_note IS NULL OR length(trim(trial_note)) BETWEEN 1 AND 500",
            name="ck_tutor_applications_trial_note",
        ),
        Index(
            "ux_tutor_applications_request_hired",
            "request_id",
            unique=True,
            postgresql_where=text("status = 'Hired'"),
            sqlite_where=text("status = 'Hired'"),
        ),
        Index(
            "ux_tutor_applications_open",
            "request_id",
            "tutor_id",
            unique=True,
            postgresql_where=text("status IN ('Pending', 'Viewed', 'TrialInvited')"),
            sqlite_where=text("status IN ('Pending', 'Viewed', 'TrialInvited')"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    request_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "tutor_requests.id", name="fk_tutor_applications_request_id", ondelete="RESTRICT"
        )
    )
    tutor_id: Mapped[UUID] = mapped_column(
        ForeignKey("tutors.user_id", name="fk_tutor_applications_tutor_id", ondelete="RESTRICT")
    )
    profile_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "tutor_profiles.id", name="fk_tutor_applications_profile_id", ondelete="RESTRICT"
        )
    )
    introduction: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="Pending")
    trial_scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    trial_note: Mapped[str | None] = mapped_column(Text)
    decision_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    request: Mapped[TutorRequest] = relationship()
    profile: Mapped["TutorProfile"] = relationship()
    tutor: Mapped[Tutor] = relationship()


class LearningRoadmap(Base):
    __tablename__ = "learning_roadmaps"
    __table_args__ = (
        UniqueConstraint("application_id", name="uq_learning_roadmaps_application_id"),
        Index("ix_learning_roadmaps_tutor_updated", "tutor_id", "updated_at", "id"),
        Index("ix_learning_roadmaps_parent_updated", "parent_id", "updated_at", "id"),
        Index("ix_learning_roadmaps_student_id", "student_id"),
        Index("ix_learning_roadmaps_subject_id", "subject_id"),
        Index("ix_learning_roadmaps_status", "status"),
        Index("ix_learning_roadmaps_approved_at", "approved_at"),
        Index("ix_learning_roadmaps_ended_at", "ended_at"),
        CheckConstraint(
            "status IN ('Draft', 'PendingParent', 'Active', 'Ended')",
            name="ck_learning_roadmaps_status",
        ),
        CheckConstraint("length(trim(goal)) BETWEEN 10 AND 1000", name="ck_learning_roadmaps_goal"),
        CheckConstraint(
            "fee_per_session BETWEEN 50000 AND 2000000 AND fee_per_session % 1000 = 0",
            name="ck_learning_roadmaps_fee",
        ),
        CheckConstraint(
            "end_date IS NULL OR end_date >= start_date", name="ck_learning_roadmaps_dates"
        ),
        CheckConstraint(
            "schedule_note IS NULL OR length(trim(schedule_note)) BETWEEN 1 AND 500",
            name="ck_learning_roadmaps_schedule_note",
        ),
        CheckConstraint(
            "parent_feedback IS NULL OR length(trim(parent_feedback)) BETWEEN 1 AND 1000",
            name="ck_learning_roadmaps_parent_feedback",
        ),
        CheckConstraint(
            "ended_at IS NULL OR status = 'Ended'",
            name="ck_learning_roadmaps_ended_at",
        ),
        CheckConstraint(
            "CASE WHEN jsonb_typeof(schedule_slots) = 'array' "
            "THEN jsonb_array_length(schedule_slots) BETWEEN 1 AND 7 ELSE false END",
            name="ck_learning_roadmaps_schedule_slots",
        ).ddl_if(dialect="postgresql"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    application_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "tutor_applications.id", name="fk_learning_roadmaps_application_id", ondelete="RESTRICT"
        )
    )
    tutor_id: Mapped[UUID] = mapped_column(
        ForeignKey("tutors.user_id", name="fk_learning_roadmaps_tutor_id", ondelete="RESTRICT")
    )
    parent_id: Mapped[UUID] = mapped_column(
        ForeignKey("parents.user_id", name="fk_learning_roadmaps_parent_id", ondelete="RESTRICT")
    )
    student_id: Mapped[UUID] = mapped_column(
        ForeignKey("students.id", name="fk_learning_roadmaps_student_id", ondelete="RESTRICT")
    )
    subject_id: Mapped[int] = mapped_column(
        SmallInteger,
        ForeignKey("subjects.id", name="fk_learning_roadmaps_subject_id", ondelete="RESTRICT"),
    )
    goal: Mapped[str] = mapped_column(Text)
    schedule_slots: Mapped[list[dict[str, str | int]]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql")
    )
    schedule_note: Mapped[str | None] = mapped_column(Text)
    fee_per_session: Mapped[int] = mapped_column(Integer)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    sessions_generated_through: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(Text, server_default="Draft")
    parent_feedback: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    application: Mapped[TutorApplication] = relationship()
    tutor: Mapped[Tutor] = relationship()
    parent: Mapped[Parent] = relationship()
    student: Mapped[Student] = relationship()
    subject: Mapped[Subject] = relationship()
    plan_items: Mapped[list["RoadmapPlanItem"]] = relationship(
        order_by="RoadmapPlanItem.week_number"
    )


class RoadmapPlanItem(Base):
    __tablename__ = "roadmap_plan_items"
    __table_args__ = (
        UniqueConstraint("roadmap_id", "week_number", name="uq_roadmap_plan_items_roadmap_week"),
        Index(
            "ix_roadmap_plan_items_behind_alert_pending",
            "roadmap_id",
            "week_number",
            postgresql_where=text("is_done = false AND behind_alerted_at IS NULL"),
            sqlite_where=text("is_done = 0 AND behind_alerted_at IS NULL"),
        ),
        CheckConstraint("week_number BETWEEN 1 AND 52", name="ck_roadmap_plan_items_week"),
        CheckConstraint("planned_sessions BETWEEN 1 AND 7", name="ck_roadmap_plan_items_sessions"),
        CheckConstraint(
            "length(trim(planned_content)) BETWEEN 1 AND 1000",
            name="ck_roadmap_plan_items_content",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    roadmap_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "learning_roadmaps.id", name="fk_roadmap_plan_items_roadmap_id", ondelete="RESTRICT"
        )
    )
    week_number: Mapped[int] = mapped_column(SmallInteger)
    planned_content: Mapped[str] = mapped_column(Text)
    planned_sessions: Mapped[int] = mapped_column(SmallInteger)
    is_done: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    behind_alerted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ClassSession(Base):
    __tablename__ = "class_sessions"
    __table_args__ = (
        Index("ix_class_sessions_roadmap_start", "roadmap_id", "scheduled_start_at"),
        Index(
            "ix_class_sessions_roadmap_status_start",
            "roadmap_id",
            "status",
            "scheduled_start_at",
        ),
        Index(
            "ix_class_sessions_upcoming_reminders",
            "scheduled_start_at",
            postgresql_where=text("status = 'Scheduled' AND reminder_sent_at IS NULL"),
        ),
        Index(
            "ix_class_sessions_pending_auto_confirm",
            "recorded_at",
            "scheduled_end_at",
            "id",
            postgresql_where=text("status = 'PendingConfirm' AND recorded_at IS NOT NULL"),
            sqlite_where=text("status = 'PendingConfirm' AND recorded_at IS NOT NULL"),
        ),
        CheckConstraint(
            "status IN ('Scheduled', 'PendingConfirm', 'Completed', 'Disputed', 'Cancelled')",
            name="ck_class_sessions_status",
        ),
        CheckConstraint(
            "scheduled_end_at > scheduled_start_at", name="ck_class_sessions_time_order"
        ),
        CheckConstraint(
            "length(trim(taught_content)) BETWEEN 5 AND 2000", name="ck_class_sessions_content"
        ),
        CheckConstraint("length(trim(homework)) <= 1000", name="ck_class_sessions_homework"),
        CheckConstraint(
            "understanding_level BETWEEN 1 AND 5", name="ck_class_sessions_understanding"
        ),
        CheckConstraint("length(trim(tutor_note)) <= 1000", name="ck_class_sessions_note"),
        CheckConstraint(
            "length(trim(dispute_reason)) BETWEEN 1 AND 500",
            name="ck_class_sessions_dispute_reason",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    roadmap_id: Mapped[UUID] = mapped_column(
        ForeignKey("learning_roadmaps.id", name="fk_class_sessions_roadmap_id", ondelete="RESTRICT")
    )
    scheduled_start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    scheduled_end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(Text, server_default="Scheduled")
    taught_content: Mapped[str | None] = mapped_column(Text)
    homework: Mapped[str | None] = mapped_column(Text)
    understanding_level: Mapped[int | None] = mapped_column(SmallInteger)
    tutor_note: Mapped[str | None] = mapped_column(Text)
    recorded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dispute_reason: Mapped[str | None] = mapped_column(Text)
    reminder_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    reschedule_requests: Mapped[list["RescheduleRequest"]] = relationship(
        order_by=lambda: (RescheduleRequest.created_at, RescheduleRequest.id)
    )


class RescheduleRequest(Base):
    __tablename__ = "reschedule_requests"
    __table_args__ = (
        UniqueConstraint("session_id", "requested_by", name="uq_reschedule_requests_actor"),
        Index("ix_reschedule_requests_requested_by", "requested_by"),
        Index(
            "uq_reschedule_requests_pending",
            "session_id",
            unique=True,
            postgresql_where=text("status = 'Pending'"),
            sqlite_where=text("status = 'Pending'"),
        ),
        CheckConstraint(
            "status IN ('Pending', 'Accepted', 'Rejected')", name="ck_reschedule_requests_status"
        ),
        CheckConstraint(
            "proposed_end_at > proposed_start_at", name="ck_reschedule_requests_time_order"
        ),
        CheckConstraint(
            "length(trim(reason)) BETWEEN 1 AND 500", name="ck_reschedule_requests_reason"
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "class_sessions.id", name="fk_reschedule_requests_session_id", ondelete="RESTRICT"
        )
    )
    requested_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_reschedule_requests_requested_by", ondelete="RESTRICT")
    )
    proposed_start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    proposed_end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="Pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Assessment(Base):
    __tablename__ = "assessments"
    __table_args__ = (
        Index("ix_assessments_roadmap_test_date", "roadmap_id", "test_date", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    roadmap_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "learning_roadmaps.id", name="fk_assessments_roadmap_id", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    test_date: Mapped[date] = mapped_column(Date, nullable=False)
    score: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False)
    target_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    roadmap: Mapped[LearningRoadmap] = relationship(foreign_keys=[roadmap_id])


class ProgressReport(Base):
    __tablename__ = "progress_reports"
    __table_args__ = (
        Index("ix_progress_reports_roadmap_period", "roadmap_id", "period_end", "generated_at"),
        Index(
            "ux_progress_reports_auto_period",
            "roadmap_id",
            "period_start",
            "period_end",
            unique=True,
            postgresql_where=text("is_auto"),
            sqlite_where=text("is_auto"),
        ),
        CheckConstraint("period_end >= period_start", name="ck_progress_reports_period_order"),
        CheckConstraint("sessions_completed >= 0", name="ck_progress_reports_sessions_completed"),
        CheckConstraint(
            "plan_completion_percent >= 0 AND plan_completion_percent <= 100",
            name="ck_progress_reports_plan_completion",
        ),
        CheckConstraint(
            "average_score IS NULL OR (average_score >= 0 AND average_score <= 10)",
            name="ck_progress_reports_average_score",
        ),
        CheckConstraint(
            "tutor_comment IS NULL OR length(trim(tutor_comment)) <= 1000",
            name="ck_progress_reports_tutor_comment",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    roadmap_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "learning_roadmaps.id", name="fk_progress_reports_roadmap_id", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    sessions_completed: Mapped[int] = mapped_column(Integer, nullable=False)
    plan_completion_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    average_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    is_behind_schedule: Mapped[bool] = mapped_column(Boolean, nullable=False)
    tutor_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_auto: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    roadmap: Mapped[LearningRoadmap] = relationship(foreign_keys=[roadmap_id])


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_entity_entity_id", "entity", "entity_id"),
        Index("ix_audit_logs_entity_created", "entity", "created_at"),
        Index("ix_audit_logs_actor_id", "actor_id"),
        CheckConstraint("length(trim(entity)) BETWEEN 1 AND 100", name="ck_audit_logs_entity"),
        CheckConstraint("length(trim(action)) BETWEEN 1 AND 100", name="ck_audit_logs_action"),
        CheckConstraint(
            "from_status IS NULL OR length(trim(from_status)) BETWEEN 1 AND 100",
            name="ck_audit_logs_from_status",
        ),
        CheckConstraint(
            "length(trim(to_status)) BETWEEN 1 AND 100", name="ck_audit_logs_to_status"
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    actor_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_audit_logs_actor_id", ondelete="RESTRICT")
    )
    entity: Mapped[str] = mapped_column(Text)
    entity_id: Mapped[UUID] = mapped_column(Uuid)
    action: Mapped[str] = mapped_column(Text)
    from_status: Mapped[str | None] = mapped_column(Text)
    to_status: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class TutorProfileSubject(Base):
    __tablename__ = "tutor_profile_subjects"
    __table_args__ = (Index("ix_tutor_profile_subjects_subject_id", "subject_id"),)

    profile_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "tutor_profiles.id", name="fk_tutor_profile_subjects_profile_id", ondelete="RESTRICT"
        ),
        primary_key=True,
    )
    subject_id: Mapped[int] = mapped_column(
        SmallInteger,
        ForeignKey("subjects.id", name="fk_tutor_profile_subjects_subject_id", ondelete="RESTRICT"),
        primary_key=True,
    )


class TutorProfile(Base):
    __tablename__ = "tutor_profiles"
    __table_args__ = (
        Index("ix_tutor_profiles_tutor_id", "tutor_id"),
        Index("ix_tutor_profiles_reviewed_by", "reviewed_by"),
        Index("ix_tutor_profiles_status_submitted", "status", "submitted_at", "created_at", "id"),
        Index("ix_tutor_profiles_status_reviewed", "status", "reviewed_at", "id"),
        Index(
            "ux_tutor_profiles_tutor_id_default",
            "tutor_id",
            unique=True,
            postgresql_where=text("is_default"),
            sqlite_where=text("is_default"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    tutor_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("tutors.user_id", name="fk_tutor_profiles_tutor_id", ondelete="RESTRICT"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    education_level: Mapped[str] = mapped_column(Text, nullable=False)
    teaching_mode: Mapped[str] = mapped_column(Text, nullable=False)
    province: Mapped[str] = mapped_column(Text, nullable=False)
    teaching_wards: Mapped[list[str]] = mapped_column(TextArray, nullable=False, default=list)
    expected_fee_per_session: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="Draft")
    availability: Mapped[str] = mapped_column(Text, nullable=False, default="Accepting")
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reject_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", name="fk_tutor_profiles_reviewed_by", ondelete="RESTRICT"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    subjects: Mapped[list[Subject]] = relationship(
        secondary="tutor_profile_subjects", order_by=Subject.id
    )
    evidences: Mapped[list["TutorProfileEvidence"]] = relationship(
        back_populates="profile",
        order_by="(TutorProfileEvidence.created_at, TutorProfileEvidence.id)",
    )
    tutor: Mapped[Tutor] = relationship(foreign_keys=[tutor_id])
    reviewer: Mapped[User | None] = relationship(foreign_keys=[reviewed_by])


class TutorProfileEvidence(Base):
    __tablename__ = "tutor_profile_evidences"
    __table_args__ = (
        Index("ix_tutor_profile_evidences_profile_id", "profile_id"),
        Index("ux_tutor_profile_evidences_file_ref", "file_ref", unique=True),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    profile_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "tutor_profiles.id", name="fk_tutor_profile_evidences_profile_id", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    file_ref: Mapped[str] = mapped_column(Text, nullable=False)
    file_name: Mapped[str] = mapped_column(Text, nullable=False)
    content_type: Mapped[str] = mapped_column(Text, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    profile: Mapped[TutorProfile] = relationship(back_populates="evidences")


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index(
            "ix_notifications_recipient_is_read_created_at",
            "recipient_id",
            "is_read",
            "created_at",
        ),
        Index("ix_notifications_recipient_created", "recipient_id", "created_at", "id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    recipient_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", name="fk_notifications_recipient_id", ondelete="RESTRICT"),
        nullable=False,
    )
    type: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    link: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_read: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class NotificationPreference(Base):
    __tablename__ = "notification_preferences"

    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", name="fk_notification_preferences_user_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    type: Mapped[str] = mapped_column(Text, primary_key=True)
    email_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )


class StudentVerification(Base):
    __tablename__ = "student_verifications"
    __table_args__ = (
        Index("ix_student_verifications_tutor_id", "tutor_id"),
        Index("ix_student_verifications_status_created_at", "status", "created_at"),
        Index("ix_student_verifications_status_reviewed", "status", "reviewed_at", "id"),
        Index("ix_student_verifications_reviewed_by", "reviewed_by"),
        Index(
            "ux_student_verifications_evidence_file_ref",
            "evidence_file_ref",
            unique=True,
        ),
        Index(
            "ux_student_verifications_tutor_id_pending",
            "tutor_id",
            unique=True,
            postgresql_where=text("status = 'Pending'"),
            sqlite_where=text("status = 'Pending'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    tutor_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "tutors.user_id", name="fk_student_verifications_tutor_id", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    university: Mapped[str] = mapped_column(Text, nullable=False)
    student_code: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_file_ref: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="Pending", server_default="Pending"
    )
    reject_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "users.id", name="fk_student_verifications_reviewed_by", ondelete="RESTRICT"
        ),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    tutor: Mapped[Tutor] = relationship(foreign_keys=[tutor_id])
    reviewer: Mapped[User | None] = relationship(foreign_keys=[reviewed_by])


class ViolationReport(Base):
    __tablename__ = "violation_reports"
    __table_args__ = (
        Index("ix_violation_reports_reporter_created", "reporter_id", "created_at", "id"),
        Index("ix_violation_reports_reported_user_id", "reported_user_id"),
        Index("ix_violation_reports_application_id", "application_id"),
        Index("ix_violation_reports_handled_by", "handled_by"),
        Index("ix_violation_reports_status_created", "status", "created_at", "id"),
        Index("ix_violation_reports_status_updated", "status", "updated_at", "id"),
        Index("ix_violation_reports_created_at", "created_at"),
        Index("ix_violation_reports_status_resolved", "status", "resolved_at"),
        Index(
            "ix_violation_reports_reported_status_resolved",
            "reported_user_id",
            "status",
            "resolved_at",
        ),
        Index(
            "ux_violation_reports_active",
            "reporter_id",
            "application_id",
            unique=True,
            postgresql_where=text("status IN ('Submitted', 'NeedMoreEvidence')"),
            sqlite_where=text("status IN ('Submitted', 'NeedMoreEvidence')"),
        ),
        CheckConstraint(
            "evidence_request IS NULL OR length(trim(evidence_request)) BETWEEN 1 AND 500",
            name="ck_violation_reports_evidence_request",
        ),
        CheckConstraint(
            "resolution IS NULL OR length(trim(resolution)) BETWEEN 1 AND 500",
            name="ck_violation_reports_resolution",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    reporter_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", name="fk_violation_reports_reporter_id", ondelete="RESTRICT"),
        nullable=False,
    )
    reported_user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "users.id", name="fk_violation_reports_reported_user_id", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    application_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "tutor_applications.id",
            name="fk_violation_reports_application_id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    category: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="Submitted", server_default="Submitted"
    )
    evidence_request: Mapped[str | None] = mapped_column(Text, nullable=True)
    supplement_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolution: Mapped[str | None] = mapped_column(Text, nullable=True)
    handled_by: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", name="fk_violation_reports_handled_by", ondelete="RESTRICT"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    reporter: Mapped[User] = relationship(foreign_keys=[reporter_id])
    reported_user: Mapped[User] = relationship(foreign_keys=[reported_user_id])
    handler: Mapped[User | None] = relationship(foreign_keys=[handled_by])
    application: Mapped[TutorApplication] = relationship(foreign_keys=[application_id])
    evidences: Mapped[list["ViolationEvidence"]] = relationship(
        back_populates="report",
        order_by="(ViolationEvidence.created_at, ViolationEvidence.id)",
    )


class ViolationEvidence(Base):
    __tablename__ = "violation_evidences"
    __table_args__ = (
        Index("ix_violation_evidences_report_id", "report_id"),
        Index("ux_violation_evidences_file_ref", "file_ref", unique=True),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    report_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "violation_reports.id", name="fk_violation_evidences_report_id", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    file_ref: Mapped[str] = mapped_column(Text, nullable=False)
    file_name: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    report: Mapped[ViolationReport] = relationship(back_populates="evidences")


class AccountSanction(Base):
    __tablename__ = "account_sanctions"
    __table_args__ = (
        Index("ix_account_sanctions_user_created", "user_id", "created_at", "id"),
        Index("ix_account_sanctions_user_type_locked_until", "user_id", "type", "locked_until"),
        Index("ux_account_sanctions_report_id", "report_id", unique=True),
        Index("ix_account_sanctions_created_by", "created_by"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", name="fk_account_sanctions_user_id", ondelete="RESTRICT"),
        nullable=False,
    )
    report_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "violation_reports.id", name="fk_account_sanctions_report_id", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    type: Mapped[str] = mapped_column(Text, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", name="fk_account_sanctions_created_by", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    user: Mapped[User] = relationship(foreign_keys=[user_id])
    report: Mapped[ViolationReport] = relationship(foreign_keys=[report_id])
    creator: Mapped[User] = relationship(foreign_keys=[created_by])


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (
        Index("ux_conversations_application_id", "application_id", unique=True),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    application_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "tutor_applications.id",
            name="fk_conversations_application_id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    application: Mapped[TutorApplication] = relationship(foreign_keys=[application_id])


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        Index("ix_messages_conversation_sent_at", "conversation_id", "sent_at", "id"),
        Index("ix_messages_sender_id", "sender_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    conversation_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "conversations.id",
            name="fk_messages_conversation_id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    sender_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", name="fk_messages_sender_id", ondelete="RESTRICT"),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    conversation: Mapped[Conversation] = relationship(foreign_keys=[conversation_id])
    sender: Mapped[User] = relationship(foreign_keys=[sender_id])


class TuitionInvoice(Base):
    __tablename__ = "tuition_invoices"
    __table_args__ = (
        UniqueConstraint("roadmap_id", "period_month", name="uq_tuition_invoices_roadmap_period"),
        Index("ix_tuition_invoices_status_due_date", "status", "due_date"),
        Index("ix_tuition_invoices_period_month", "period_month"),
        Index(
            "ix_tuition_invoices_roadmap_period",
            "roadmap_id",
            "period_month",
            "created_at",
            "id",
        ),
        CheckConstraint("session_count >= 1", name="ck_tuition_invoices_session_count"),
        CheckConstraint("amount >= 0", name="ck_tuition_invoices_amount"),
        CheckConstraint("due_date > period_month", name="ck_tuition_invoices_due_date"),
        CheckConstraint(
            "status IN ('Unpaid', 'Overdue', 'Paid')", name="ck_tuition_invoices_status"
        ),
        CheckConstraint(
            "EXTRACT(DAY FROM period_month) = 1", name="ck_tuition_invoices_period_day"
        ).ddl_if(dialect="postgresql"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    roadmap_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "learning_roadmaps.id", name="fk_tuition_invoices_roadmap_id", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    period_month: Mapped[date] = mapped_column(Date, nullable=False)
    session_count: Mapped[int] = mapped_column(Integer, nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="Unpaid")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    roadmap: Mapped[LearningRoadmap] = relationship(foreign_keys=[roadmap_id])
    payment: Mapped["Payment | None"] = relationship(back_populates="invoice", uselist=False)


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        UniqueConstraint("invoice_id", name="uq_payments_invoice_id"),
        Index("ix_payments_recorded_by", "recorded_by"),
        CheckConstraint("amount >= 0", name="ck_payments_amount"),
        CheckConstraint("method IN ('Cash', 'BankTransfer')", name="ck_payments_method"),
        CheckConstraint(
            "transaction_code IS NULL OR length(trim(transaction_code)) BETWEEN 1 AND 100",
            name="ck_payments_transaction_code",
        ),
        CheckConstraint(
            "method <> 'BankTransfer' OR "
            "(transaction_code IS NOT NULL AND length(trim(transaction_code)) BETWEEN 1 AND 100)",
            name="ck_payments_bank_transfer_code",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    invoice_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("tuition_invoices.id", name="fk_payments_invoice_id", ondelete="RESTRICT"),
        nullable=False,
    )
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    method: Mapped[str] = mapped_column(Text, nullable=False)
    transaction_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_by: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", name="fk_payments_recorded_by", ondelete="RESTRICT"),
        nullable=False,
    )
    paid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    confirmed_by_tutor_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    invoice: Mapped[TuitionInvoice] = relationship(
        foreign_keys=[invoice_id], back_populates="payment"
    )
    recorder: Mapped[User] = relationship(foreign_keys=[recorded_by])


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        UniqueConstraint("roadmap_id", "reviewer_id", name="uq_reviews_roadmap_reviewer"),
        Index("ix_reviews_reviewee_created", "reviewee_id", "created_at", "id"),
        Index("ix_reviews_reviewer_id", "reviewer_id"),
        CheckConstraint("reviewer_id <> reviewee_id", name="ck_reviews_distinct_parties"),
        CheckConstraint("stars BETWEEN 1 AND 5", name="ck_reviews_stars"),
        CheckConstraint(
            "comment IS NULL OR length(trim(comment)) BETWEEN 1 AND 1000",
            name="ck_reviews_comment",
        ),
        CheckConstraint(
            "reply IS NULL OR length(trim(reply)) BETWEEN 1 AND 1000",
            name="ck_reviews_reply",
        ),
        CheckConstraint(
            "(reply IS NULL AND replied_at IS NULL) "
            "OR (reply IS NOT NULL AND replied_at IS NOT NULL)",
            name="ck_reviews_reply_pair",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    roadmap_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("learning_roadmaps.id", name="fk_reviews_roadmap_id", ondelete="RESTRICT"),
        nullable=False,
    )
    reviewer_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", name="fk_reviews_reviewer_id", ondelete="RESTRICT"),
        nullable=False,
    )
    reviewee_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", name="fk_reviews_reviewee_id", ondelete="RESTRICT"),
        nullable=False,
    )
    stars: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    reply: Mapped[str | None] = mapped_column(Text, nullable=True)
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    roadmap: Mapped[LearningRoadmap] = relationship(foreign_keys=[roadmap_id])
    reviewer: Mapped[User] = relationship(foreign_keys=[reviewer_id])
    reviewee: Mapped[User] = relationship(foreign_keys=[reviewee_id])


class ReputationFlag(Base):
    __tablename__ = "reputation_flags"
    __table_args__ = (
        Index(
            "ux_reputation_flags_report_id",
            "report_id",
            unique=True,
            postgresql_where=text("report_id IS NOT NULL"),
            sqlite_where=text("report_id IS NOT NULL"),
        ),
        Index(
            "ux_reputation_flags_open_low_rating",
            "tutor_id",
            unique=True,
            postgresql_where=text("kind = 'LowRating' AND handled_at IS NULL"),
            sqlite_where=text("kind = 'LowRating' AND handled_at IS NULL"),
        ),
        Index("ix_reputation_flags_handled_created", "handled_at", "created_at", "id"),
        Index("ix_reputation_flags_tutor_kind_handled", "tutor_id", "kind", "handled_at"),
        Index("ix_reputation_flags_handled_by", "handled_by"),
        CheckConstraint(
            "kind IN ('LowRating', 'FraudReport')", name="ck_reputation_flags_kind"
        ),
        CheckConstraint(
            "length(trim(reason)) BETWEEN 1 AND 500", name="ck_reputation_flags_reason"
        ),
        CheckConstraint(
            "handling_note IS NULL OR length(trim(handling_note)) BETWEEN 1 AND 500",
            name="ck_reputation_flags_handling_note",
        ),
        CheckConstraint(
            "(kind <> 'FraudReport' OR report_id IS NOT NULL) AND "
            "(kind <> 'LowRating' OR report_id IS NULL)",
            name="ck_reputation_flags_kind_report",
        ),
        CheckConstraint(
            "(handled_at IS NULL AND handled_by IS NULL AND handling_note IS NULL) OR "
            "(handled_at IS NOT NULL AND handled_by IS NOT NULL AND handling_note IS NOT NULL)",
            name="ck_reputation_flags_handled_fields",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    tutor_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("tutors.user_id", name="fk_reputation_flags_tutor_id", ondelete="RESTRICT"),
        nullable=False,
    )
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    report_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "violation_reports.id", name="fk_reputation_flags_report_id", ondelete="RESTRICT"
        ),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    handled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    handled_by: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", name="fk_reputation_flags_handled_by", ondelete="RESTRICT"),
        nullable=True,
    )
    handling_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    tutor: Mapped[Tutor] = relationship(foreign_keys=[tutor_id])
    report: Mapped[ViolationReport | None] = relationship(foreign_keys=[report_id])
    handler: Mapped[User | None] = relationship(foreign_keys=[handled_by])


class WorkerJobState(Base):
    __tablename__ = "worker_job_states"

    job_name: Mapped[str] = mapped_column(Text, primary_key=True)
    last_run_date: Mapped[date] = mapped_column(Date, nullable=False)
    last_run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
