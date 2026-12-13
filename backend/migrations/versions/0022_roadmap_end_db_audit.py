"""Kết thúc lộ trình học và bổ sung CHECK, index toàn DB (FR-15, S09-02)."""

import sqlalchemy as sa
from alembic import op

revision = "0022_roadmap_end_db_audit"
down_revision = "0021_reviews_reputation_flags"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "learning_roadmaps",
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_check_constraint(
        "ck_learning_roadmaps_ended_at",
        "learning_roadmaps",
        "ended_at IS NULL OR status = 'Ended'",
    )

    op.create_check_constraint(
        "ck_tutor_applications_introduction",
        "tutor_applications",
        "length(trim(introduction)) BETWEEN 1 AND 1000",
    )
    op.create_check_constraint(
        "ck_tutor_applications_trial_note",
        "tutor_applications",
        "trial_note IS NULL OR length(trim(trial_note)) BETWEEN 1 AND 500",
    )

    op.create_check_constraint(
        "ck_violation_reports_evidence_request",
        "violation_reports",
        "evidence_request IS NULL OR length(trim(evidence_request)) BETWEEN 1 AND 500",
    )
    op.create_check_constraint(
        "ck_violation_reports_resolution",
        "violation_reports",
        "resolution IS NULL OR length(trim(resolution)) BETWEEN 1 AND 500",
    )

    op.create_check_constraint(
        "ck_audit_logs_entity",
        "audit_logs",
        "length(trim(entity)) BETWEEN 1 AND 100",
    )
    op.create_check_constraint(
        "ck_audit_logs_action",
        "audit_logs",
        "length(trim(action)) BETWEEN 1 AND 100",
    )
    op.create_check_constraint(
        "ck_audit_logs_from_status",
        "audit_logs",
        "from_status IS NULL OR length(trim(from_status)) BETWEEN 1 AND 100",
    )
    op.create_check_constraint(
        "ck_audit_logs_to_status",
        "audit_logs",
        "length(trim(to_status)) BETWEEN 1 AND 100",
    )

    op.create_index(
        "ix_tutor_requests_parent_student", "tutor_requests", ["parent_id", "student_id"]
    )
    op.create_index("ix_tutor_requests_reviewed_by", "tutor_requests", ["reviewed_by"])
    op.create_index("ix_tutor_applications_profile_id", "tutor_applications", ["profile_id"])
    op.create_index("ix_learning_roadmaps_student_id", "learning_roadmaps", ["student_id"])
    op.create_index("ix_learning_roadmaps_subject_id", "learning_roadmaps", ["subject_id"])
    op.create_index(
        "ix_class_sessions_roadmap_status_start",
        "class_sessions",
        ["roadmap_id", "status", "scheduled_start_at"],
    )
    op.create_index(
        "ix_class_sessions_pending_auto_confirm",
        "class_sessions",
        ["recorded_at", "scheduled_end_at", "id"],
        postgresql_where=sa.text("status = 'PendingConfirm' AND recorded_at IS NOT NULL"),
    )
    op.create_index(
        "ix_reschedule_requests_requested_by", "reschedule_requests", ["requested_by"]
    )
    op.create_index("ix_audit_logs_actor_id", "audit_logs", ["actor_id"])
    op.create_index(
        "ix_violation_reports_application_id", "violation_reports", ["application_id"]
    )
    op.create_index("ix_violation_reports_handled_by", "violation_reports", ["handled_by"])
    op.create_index("ix_reputation_flags_handled_by", "reputation_flags", ["handled_by"])


def downgrade() -> None:
    op.drop_index("ix_reputation_flags_handled_by", table_name="reputation_flags")
    op.drop_index("ix_violation_reports_handled_by", table_name="violation_reports")
    op.drop_index("ix_violation_reports_application_id", table_name="violation_reports")
    op.drop_index("ix_audit_logs_actor_id", table_name="audit_logs")
    op.drop_index("ix_reschedule_requests_requested_by", table_name="reschedule_requests")
    op.drop_index("ix_class_sessions_pending_auto_confirm", table_name="class_sessions")
    op.drop_index("ix_class_sessions_roadmap_status_start", table_name="class_sessions")
    op.drop_index("ix_learning_roadmaps_subject_id", table_name="learning_roadmaps")
    op.drop_index("ix_learning_roadmaps_student_id", table_name="learning_roadmaps")
    op.drop_index("ix_tutor_applications_profile_id", table_name="tutor_applications")
    op.drop_index("ix_tutor_requests_reviewed_by", table_name="tutor_requests")
    op.drop_index("ix_tutor_requests_parent_student", table_name="tutor_requests")

    op.drop_constraint("ck_audit_logs_to_status", "audit_logs", type_="check")
    op.drop_constraint("ck_audit_logs_from_status", "audit_logs", type_="check")
    op.drop_constraint("ck_audit_logs_action", "audit_logs", type_="check")
    op.drop_constraint("ck_audit_logs_entity", "audit_logs", type_="check")

    op.drop_constraint("ck_violation_reports_resolution", "violation_reports", type_="check")
    op.drop_constraint("ck_violation_reports_evidence_request", "violation_reports", type_="check")

    op.drop_constraint("ck_tutor_applications_trial_note", "tutor_applications", type_="check")
    op.drop_constraint("ck_tutor_applications_introduction", "tutor_applications", type_="check")

    op.drop_constraint("ck_learning_roadmaps_ended_at", "learning_roadmaps", type_="check")
    op.drop_column("learning_roadmaps", "ended_at")
