"""Tạo bảng báo cáo vi phạm và minh chứng vi phạm (FR-30)."""

import sqlalchemy as sa
from alembic import op

revision = "0011_violation_reports"
down_revision = "0010_recruitment_ooad_fields"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "violation_reports",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("reporter_id", sa.Uuid(), nullable=False),
        sa.Column("reported_user_id", sa.Uuid(), nullable=False),
        sa.Column("application_id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default="Submitted", nullable=False),
        sa.Column("evidence_request", sa.Text(), nullable=True),
        sa.Column("supplement_note", sa.Text(), nullable=True),
        sa.Column("resolution", sa.Text(), nullable=True),
        sa.Column("handled_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_violation_reports"),
        sa.ForeignKeyConstraint(
            ["reporter_id"],
            ["users.id"],
            name="fk_violation_reports_reporter_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reported_user_id"],
            ["users.id"],
            name="fk_violation_reports_reported_user_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["tutor_applications.id"],
            name="fk_violation_reports_application_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["handled_by"],
            ["users.id"],
            name="fk_violation_reports_handled_by",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "category IN ('Fraud', 'NoShow', 'Harassment', 'Payment', 'Other')",
            name="ck_violation_reports_category",
        ),
        sa.CheckConstraint(
            "status IN ('Submitted', 'NeedMoreEvidence', 'Resolved', 'Dismissed')",
            name="ck_violation_reports_status",
        ),
        sa.CheckConstraint(
            "char_length(btrim(description)) BETWEEN 20 AND 2000",
            name="ck_violation_reports_description",
        ),
        sa.CheckConstraint(
            "supplement_note IS NULL OR char_length(btrim(supplement_note)) BETWEEN 1 AND 1000",
            name="ck_violation_reports_supplement_note",
        ),
        sa.CheckConstraint(
            "reporter_id <> reported_user_id",
            name="ck_violation_reports_parties_diff",
        ),
    )
    op.create_index(
        "ix_violation_reports_reporter_created",
        "violation_reports",
        ["reporter_id", "created_at", "id"],
    )
    op.create_index(
        "ix_violation_reports_reported_user_id",
        "violation_reports",
        ["reported_user_id"],
    )
    op.create_index(
        "ix_violation_reports_status_created",
        "violation_reports",
        ["status", "created_at", "id"],
    )
    op.create_index(
        "ux_violation_reports_active",
        "violation_reports",
        ["reporter_id", "application_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('Submitted', 'NeedMoreEvidence')"),
    )

    op.create_table(
        "violation_evidences",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("report_id", sa.Uuid(), nullable=False),
        sa.Column("file_ref", sa.Text(), nullable=False),
        sa.Column("file_name", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_violation_evidences"),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["violation_reports.id"],
            name="fk_violation_evidences_report_id",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ix_violation_evidences_report_id",
        "violation_evidences",
        ["report_id"],
    )
    op.create_index(
        "ux_violation_evidences_file_ref",
        "violation_evidences",
        ["file_ref"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ux_violation_evidences_file_ref", table_name="violation_evidences")
    op.drop_index("ix_violation_evidences_report_id", table_name="violation_evidences")
    op.drop_table("violation_evidences")

    op.drop_index("ux_violation_reports_active", table_name="violation_reports")
    op.drop_index("ix_violation_reports_status_created", table_name="violation_reports")
    op.drop_index("ix_violation_reports_reported_user_id", table_name="violation_reports")
    op.drop_index("ix_violation_reports_reporter_created", table_name="violation_reports")
    op.drop_table("violation_reports")
