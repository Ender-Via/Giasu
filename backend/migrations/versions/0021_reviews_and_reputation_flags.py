"""Tạo bảng reviews, reputation_flags, worker_job_states (FR-27..29)."""

import sqlalchemy as sa
from alembic import op

revision = "0021_reviews_and_reputation_flags"
down_revision = "0020_tuition_invoices"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "tutors",
        sa.Column("reputation_calculated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "parents",
        sa.Column("reputation_calculated_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("roadmap_id", sa.Uuid(), nullable=False),
        sa.Column("reviewer_id", sa.Uuid(), nullable=False),
        sa.Column("reviewee_id", sa.Uuid(), nullable=False),
        sa.Column("stars", sa.SmallInteger(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("reply", sa.Text(), nullable=True),
        sa.Column("replied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_reviews"),
        sa.ForeignKeyConstraint(
            ["roadmap_id"],
            ["learning_roadmaps.id"],
            name="fk_reviews_roadmap_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_id"],
            ["users.id"],
            name="fk_reviews_reviewer_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reviewee_id"],
            ["users.id"],
            name="fk_reviews_reviewee_id",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("roadmap_id", "reviewer_id", name="uq_reviews_roadmap_reviewer"),
        sa.CheckConstraint("reviewer_id <> reviewee_id", name="ck_reviews_distinct_parties"),
        sa.CheckConstraint("stars BETWEEN 1 AND 5", name="ck_reviews_stars"),
        sa.CheckConstraint(
            "comment IS NULL OR length(trim(comment)) BETWEEN 1 AND 1000",
            name="ck_reviews_comment",
        ),
        sa.CheckConstraint(
            "reply IS NULL OR length(trim(reply)) BETWEEN 1 AND 1000",
            name="ck_reviews_reply",
        ),
        sa.CheckConstraint(
            "(reply IS NULL AND replied_at IS NULL) OR "
            "(reply IS NOT NULL AND replied_at IS NOT NULL)",
            name="ck_reviews_reply_pair",
        ),
    )
    op.create_index(
        "ix_reviews_reviewee_created",
        "reviews",
        ["reviewee_id", "created_at", "id"],
    )
    op.create_index("ix_reviews_reviewer_id", "reviews", ["reviewer_id"])

    op.create_table(
        "reputation_flags",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tutor_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("report_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("handled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("handled_by", sa.Uuid(), nullable=True),
        sa.Column("handling_note", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_reputation_flags"),
        sa.ForeignKeyConstraint(
            ["tutor_id"],
            ["tutors.user_id"],
            name="fk_reputation_flags_tutor_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["violation_reports.id"],
            name="fk_reputation_flags_report_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["handled_by"],
            ["users.id"],
            name="fk_reputation_flags_handled_by",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("kind IN ('LowRating', 'FraudReport')", name="ck_reputation_flags_kind"),
        sa.CheckConstraint(
            "length(trim(reason)) BETWEEN 1 AND 500",
            name="ck_reputation_flags_reason",
        ),
        sa.CheckConstraint(
            "handling_note IS NULL OR length(trim(handling_note)) BETWEEN 1 AND 500",
            name="ck_reputation_flags_handling_note",
        ),
        sa.CheckConstraint(
            "(kind <> 'FraudReport' OR report_id IS NOT NULL) AND "
            "(kind <> 'LowRating' OR report_id IS NULL)",
            name="ck_reputation_flags_kind_report",
        ),
        sa.CheckConstraint(
            "(handled_at IS NULL AND handled_by IS NULL AND handling_note IS NULL) OR "
            "(handled_at IS NOT NULL AND handled_by IS NOT NULL AND handling_note IS NOT NULL)",
            name="ck_reputation_flags_handled_fields",
        ),
    )
    op.create_index(
        "ux_reputation_flags_report_id",
        "reputation_flags",
        ["report_id"],
        unique=True,
        postgresql_where=sa.text("report_id IS NOT NULL"),
    )
    op.create_index(
        "ux_reputation_flags_open_low_rating",
        "reputation_flags",
        ["tutor_id"],
        unique=True,
        postgresql_where=sa.text("kind = 'LowRating' AND handled_at IS NULL"),
    )
    op.create_index(
        "ix_reputation_flags_handled_created",
        "reputation_flags",
        ["handled_at", "created_at", "id"],
    )
    op.create_index(
        "ix_reputation_flags_tutor_kind_handled",
        "reputation_flags",
        ["tutor_id", "kind", "handled_at"],
    )

    op.create_table(
        "worker_job_states",
        sa.Column("job_name", sa.Text(), nullable=False),
        sa.Column("last_run_date", sa.Date(), nullable=False),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("job_name", name="pk_worker_job_states"),
    )


def downgrade() -> None:
    op.drop_table("worker_job_states")
    op.drop_index("ix_reputation_flags_tutor_kind_handled", table_name="reputation_flags")
    op.drop_index("ix_reputation_flags_handled_created", table_name="reputation_flags")
    op.drop_index("ux_reputation_flags_open_low_rating", table_name="reputation_flags")
    op.drop_index("ux_reputation_flags_report_id", table_name="reputation_flags")
    op.drop_table("reputation_flags")
    op.drop_index("ix_reviews_reviewer_id", table_name="reviews")
    op.drop_index("ix_reviews_reviewee_created", table_name="reviews")
    op.drop_table("reviews")
    op.drop_column("parents", "reputation_calculated_at")
    op.drop_column("tutors", "reputation_calculated_at")
