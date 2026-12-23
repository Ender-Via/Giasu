"""Bổ sung index tối ưu các truy vấn danh sách và thống kê quản trị (NFR-01, S11-03)."""

import sqlalchemy as sa
from alembic import op

revision = "0023_list_query_indexes"
down_revision = "0022_roadmap_end_db_audit"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_tutor_requests_created_at", "tutor_requests", ["created_at"])
    op.create_index(
        "ix_tutor_requests_recruiting_filters",
        "tutor_requests",
        ["subject_id", "province", "teaching_mode", "reviewed_at", "id"],
        postgresql_where=sa.text("status = 'Recruiting'"),
    )
    op.create_index(
        "ix_tutor_applications_tutor_updated",
        "tutor_applications",
        ["tutor_id", "updated_at", "id"],
    )
    op.create_index(
        "ix_tutor_applications_request_created",
        "tutor_applications",
        ["request_id", "created_at", "id"],
    )
    op.create_index("ix_learning_roadmaps_status", "learning_roadmaps", ["status"])
    op.create_index("ix_learning_roadmaps_approved_at", "learning_roadmaps", ["approved_at"])
    op.create_index("ix_learning_roadmaps_ended_at", "learning_roadmaps", ["ended_at"])
    op.create_index("ix_audit_logs_entity_created", "audit_logs", ["entity", "created_at"])
    op.create_index(
        "ix_tutor_profiles_status_submitted",
        "tutor_profiles",
        ["status", "submitted_at", "created_at", "id"],
    )
    op.create_index(
        "ix_tutor_profiles_status_reviewed",
        "tutor_profiles",
        ["status", "reviewed_at", "id"],
    )
    op.create_index(
        "ix_notifications_recipient_created",
        "notifications",
        ["recipient_id", "created_at", "id"],
    )
    op.create_index(
        "ix_student_verifications_status_reviewed",
        "student_verifications",
        ["status", "reviewed_at", "id"],
    )
    op.create_index("ix_violation_reports_created_at", "violation_reports", ["created_at"])
    op.create_index(
        "ix_violation_reports_status_resolved",
        "violation_reports",
        ["status", "resolved_at"],
    )
    op.create_index("ix_tuition_invoices_period_month", "tuition_invoices", ["period_month"])


def downgrade() -> None:
    op.drop_index("ix_tuition_invoices_period_month", table_name="tuition_invoices")
    op.drop_index("ix_violation_reports_status_resolved", table_name="violation_reports")
    op.drop_index("ix_violation_reports_created_at", table_name="violation_reports")
    op.drop_index("ix_student_verifications_status_reviewed", table_name="student_verifications")
    op.drop_index("ix_notifications_recipient_created", table_name="notifications")
    op.drop_index("ix_tutor_profiles_status_reviewed", table_name="tutor_profiles")
    op.drop_index("ix_tutor_profiles_status_submitted", table_name="tutor_profiles")
    op.drop_index("ix_audit_logs_entity_created", table_name="audit_logs")
    op.drop_index("ix_learning_roadmaps_ended_at", table_name="learning_roadmaps")
    op.drop_index("ix_learning_roadmaps_approved_at", table_name="learning_roadmaps")
    op.drop_index("ix_learning_roadmaps_status", table_name="learning_roadmaps")
    op.drop_index("ix_tutor_applications_request_created", table_name="tutor_applications")
    op.drop_index("ix_tutor_applications_tutor_updated", table_name="tutor_applications")
    op.drop_index("ix_tutor_requests_recruiting_filters", table_name="tutor_requests")
    op.drop_index("ix_tutor_requests_created_at", table_name="tutor_requests")
