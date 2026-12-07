"""Tạo bảng báo cáo tiến độ và cột đánh dấu cảnh báo lệch tiến độ (FR-22, FR-23)."""

import sqlalchemy as sa
from alembic import op

revision = "0019_progress_reports"
down_revision = "0018_class_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "roadmap_plan_items",
        sa.Column("behind_alerted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_roadmap_plan_items_behind_alert_pending",
        "roadmap_plan_items",
        ["roadmap_id", "week_number"],
        postgresql_where=sa.text("is_done = false AND behind_alerted_at IS NULL"),
    )

    op.create_table(
        "progress_reports",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("roadmap_id", sa.Uuid(), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("sessions_completed", sa.Integer(), nullable=False),
        sa.Column("plan_completion_percent", sa.Numeric(5, 2), nullable=False),
        sa.Column("average_score", sa.Numeric(4, 2), nullable=True),
        sa.Column("is_behind_schedule", sa.Boolean(), nullable=False),
        sa.Column("tutor_comment", sa.Text(), nullable=True),
        sa.Column("is_auto", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_progress_reports"),
        sa.ForeignKeyConstraint(
            ["roadmap_id"],
            ["learning_roadmaps.id"],
            name="fk_progress_reports_roadmap_id",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("period_end >= period_start", name="ck_progress_reports_period_order"),
        sa.CheckConstraint(
            "sessions_completed >= 0", name="ck_progress_reports_sessions_completed"
        ),
        sa.CheckConstraint(
            "plan_completion_percent >= 0 AND plan_completion_percent <= 100",
            name="ck_progress_reports_plan_completion",
        ),
        sa.CheckConstraint(
            "average_score IS NULL OR (average_score >= 0 AND average_score <= 10)",
            name="ck_progress_reports_average_score",
        ),
        sa.CheckConstraint(
            "tutor_comment IS NULL OR length(trim(tutor_comment)) <= 1000",
            name="ck_progress_reports_tutor_comment",
        ),
    )
    op.create_index(
        "ix_progress_reports_roadmap_period",
        "progress_reports",
        ["roadmap_id", "period_end", "generated_at"],
    )
    op.create_index(
        "ux_progress_reports_auto_period",
        "progress_reports",
        ["roadmap_id", "period_start", "period_end"],
        unique=True,
        postgresql_where=sa.text("is_auto"),
    )


def downgrade() -> None:
    op.drop_index("ux_progress_reports_auto_period", table_name="progress_reports")
    op.drop_index("ix_progress_reports_roadmap_period", table_name="progress_reports")
    op.drop_table("progress_reports")
    op.drop_index("ix_roadmap_plan_items_behind_alert_pending", table_name="roadmap_plan_items")
    op.drop_column("roadmap_plan_items", "behind_alerted_at")
