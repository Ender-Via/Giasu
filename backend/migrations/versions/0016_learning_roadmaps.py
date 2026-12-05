"""Tạo bảng lộ trình học và kế hoạch tuần (FR-15 đến FR-17)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0016_learning_roadmaps"
down_revision = "0015_account_sanctions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "learning_roadmaps",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("application_id", sa.Uuid(), nullable=False),
        sa.Column("tutor_id", sa.Uuid(), nullable=False),
        sa.Column("parent_id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("subject_id", sa.SmallInteger(), nullable=False),
        sa.Column("goal", sa.Text(), nullable=False),
        sa.Column("schedule_slots", JSONB(), nullable=False),
        sa.Column("schedule_note", sa.Text(), nullable=True),
        sa.Column("fee_per_session", sa.Integer(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False, server_default="Draft"),
        sa.Column("parent_feedback", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["tutor_applications.id"],
            name="fk_learning_roadmaps_application_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tutor_id"],
            ["tutors.user_id"],
            name="fk_learning_roadmaps_tutor_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["parents.user_id"],
            name="fk_learning_roadmaps_parent_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["students.id"],
            name="fk_learning_roadmaps_student_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["subject_id"],
            ["subjects.id"],
            name="fk_learning_roadmaps_subject_id",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("application_id", name="uq_learning_roadmaps_application_id"),
        sa.CheckConstraint(
            "status IN ('Draft', 'PendingParent', 'Active', 'Ended')",
            name="ck_learning_roadmaps_status",
        ),
        sa.CheckConstraint(
            "length(trim(goal)) BETWEEN 10 AND 1000", name="ck_learning_roadmaps_goal"
        ),
        sa.CheckConstraint(
            "fee_per_session BETWEEN 50000 AND 2000000 AND fee_per_session % 1000 = 0",
            name="ck_learning_roadmaps_fee",
        ),
        sa.CheckConstraint(
            "end_date IS NULL OR end_date >= start_date", name="ck_learning_roadmaps_dates"
        ),
        sa.CheckConstraint(
            "schedule_note IS NULL OR length(trim(schedule_note)) BETWEEN 1 AND 500",
            name="ck_learning_roadmaps_schedule_note",
        ),
        sa.CheckConstraint(
            "parent_feedback IS NULL OR length(trim(parent_feedback)) BETWEEN 1 AND 1000",
            name="ck_learning_roadmaps_parent_feedback",
        ),
        sa.CheckConstraint(
            "CASE WHEN jsonb_typeof(schedule_slots) = 'array' "
            "THEN jsonb_array_length(schedule_slots) BETWEEN 1 AND 7 ELSE false END",
            name="ck_learning_roadmaps_schedule_slots",
        ),
    )
    op.create_index(
        "ix_learning_roadmaps_tutor_updated", "learning_roadmaps", ["tutor_id", "updated_at", "id"]
    )
    op.create_index(
        "ix_learning_roadmaps_parent_updated",
        "learning_roadmaps",
        ["parent_id", "updated_at", "id"],
    )
    op.create_table(
        "roadmap_plan_items",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("roadmap_id", sa.Uuid(), nullable=False),
        sa.Column("week_number", sa.SmallInteger(), nullable=False),
        sa.Column("planned_content", sa.Text(), nullable=False),
        sa.Column("planned_sessions", sa.SmallInteger(), nullable=False),
        sa.Column("is_done", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.ForeignKeyConstraint(
            ["roadmap_id"],
            ["learning_roadmaps.id"],
            name="fk_roadmap_plan_items_roadmap_id",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("roadmap_id", "week_number", name="uq_roadmap_plan_items_roadmap_week"),
        sa.CheckConstraint("week_number BETWEEN 1 AND 52", name="ck_roadmap_plan_items_week"),
        sa.CheckConstraint(
            "planned_sessions BETWEEN 1 AND 7", name="ck_roadmap_plan_items_sessions"
        ),
        sa.CheckConstraint(
            "length(trim(planned_content)) BETWEEN 1 AND 1000",
            name="ck_roadmap_plan_items_content",
        ),
    )


def downgrade() -> None:
    op.drop_table("roadmap_plan_items")
    op.drop_index("ix_learning_roadmaps_parent_updated", table_name="learning_roadmaps")
    op.drop_index("ix_learning_roadmaps_tutor_updated", table_name="learning_roadmaps")
    op.drop_table("learning_roadmaps")
