"""Tạo bảng bài kiểm tra và điểm số theo lộ trình (FR-21)."""

import sqlalchemy as sa
from alembic import op

revision = "0017_assessments"
down_revision = "0016_learning_roadmaps"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assessments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("roadmap_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("test_date", sa.Date(), nullable=False),
        sa.Column("score", sa.Numeric(4, 2), nullable=False),
        sa.Column("target_score", sa.Numeric(4, 2), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_assessments"),
        sa.ForeignKeyConstraint(
            ["roadmap_id"],
            ["learning_roadmaps.id"],
            name="fk_assessments_roadmap_id",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "char_length(btrim(title)) BETWEEN 2 AND 150",
            name="ck_assessments_title",
        ),
        sa.CheckConstraint(
            "score >= 0 AND score <= 10",
            name="ck_assessments_score",
        ),
        sa.CheckConstraint(
            "target_score IS NULL OR (target_score >= 0 AND target_score <= 10)",
            name="ck_assessments_target_score",
        ),
        sa.CheckConstraint(
            "note IS NULL OR char_length(btrim(note)) <= 500",
            name="ck_assessments_note",
        ),
    )
    op.create_index(
        "ix_assessments_roadmap_test_date",
        "assessments",
        ["roadmap_id", "test_date", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_assessments_roadmap_test_date", table_name="assessments")
    op.drop_table("assessments")
