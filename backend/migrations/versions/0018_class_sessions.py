"""Tạo buổi học và đề nghị đổi lịch theo lộ trình (FR-18..20)."""

import sqlalchemy as sa
from alembic import op

revision = "0018_class_sessions"
down_revision = "0017_assessments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("learning_roadmaps", sa.Column("sessions_generated_through", sa.Date()))
    op.create_table(
        "class_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("roadmap_id", sa.Uuid(), nullable=False),
        sa.Column("scheduled_start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("scheduled_end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="Scheduled"),
        sa.Column("taught_content", sa.Text()),
        sa.Column("homework", sa.Text()),
        sa.Column("understanding_level", sa.SmallInteger()),
        sa.Column("tutor_note", sa.Text()),
        sa.Column("recorded_at", sa.DateTime(timezone=True)),
        sa.Column("confirmed_at", sa.DateTime(timezone=True)),
        sa.Column("dispute_reason", sa.Text()),
        sa.Column("reminder_sent_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["roadmap_id"],
            ["learning_roadmaps.id"],
            name="fk_class_sessions_roadmap_id",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('Scheduled', 'PendingConfirm', 'Completed', 'Disputed', 'Cancelled')",
            name="ck_class_sessions_status",
        ),
        sa.CheckConstraint(
            "scheduled_end_at > scheduled_start_at", name="ck_class_sessions_time_order"
        ),
        sa.CheckConstraint(
            "length(trim(taught_content)) BETWEEN 5 AND 2000", name="ck_class_sessions_content"
        ),
        sa.CheckConstraint("length(trim(homework)) <= 1000", name="ck_class_sessions_homework"),
        sa.CheckConstraint(
            "understanding_level BETWEEN 1 AND 5", name="ck_class_sessions_understanding"
        ),
        sa.CheckConstraint("length(trim(tutor_note)) <= 1000", name="ck_class_sessions_note"),
        sa.CheckConstraint(
            "length(trim(dispute_reason)) BETWEEN 1 AND 500",
            name="ck_class_sessions_dispute_reason",
        ),
    )
    op.create_index(
        "ix_class_sessions_roadmap_start", "class_sessions", ["roadmap_id", "scheduled_start_at"]
    )
    op.create_index(
        "ix_class_sessions_upcoming_reminders",
        "class_sessions",
        ["scheduled_start_at"],
        postgresql_where=sa.text("status = 'Scheduled' AND reminder_sent_at IS NULL"),
    )
    op.create_table(
        "reschedule_requests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("requested_by", sa.Uuid(), nullable=False),
        sa.Column("proposed_start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("proposed_end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="Pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("responded_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["class_sessions.id"],
            name="fk_reschedule_requests_session_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["requested_by"],
            ["users.id"],
            name="fk_reschedule_requests_requested_by",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("session_id", "requested_by", name="uq_reschedule_requests_actor"),
        sa.CheckConstraint(
            "status IN ('Pending', 'Accepted', 'Rejected')", name="ck_reschedule_requests_status"
        ),
        sa.CheckConstraint(
            "proposed_end_at > proposed_start_at", name="ck_reschedule_requests_time_order"
        ),
        sa.CheckConstraint(
            "length(trim(reason)) BETWEEN 1 AND 500", name="ck_reschedule_requests_reason"
        ),
    )
    op.create_index(
        "uq_reschedule_requests_pending",
        "reschedule_requests",
        ["session_id"],
        unique=True,
        postgresql_where=sa.text("status = 'Pending'"),
    )


def downgrade() -> None:
    op.drop_table("reschedule_requests")
    op.drop_table("class_sessions")
    op.drop_column("learning_roadmaps", "sessions_generated_through")
