"""Tạo bảng chế tài tài khoản và index tra cứu lịch sử vi phạm (FR-31, D23)."""

import sqlalchemy as sa
from alembic import op

revision = "0015_account_sanctions"
down_revision = "0014_chat_conversations_messages"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "account_sanctions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("report_id", sa.Uuid(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_account_sanctions"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_account_sanctions_user_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["violation_reports.id"],
            name="fk_account_sanctions_report_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_account_sanctions_created_by",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "type IN ('Warning', 'FeatureLock', 'PermanentBan')",
            name="ck_account_sanctions_type",
        ),
        sa.CheckConstraint(
            "(type = 'FeatureLock' AND locked_until IS NOT NULL) "
            "OR (type <> 'FeatureLock' AND locked_until IS NULL)",
            name="ck_account_sanctions_locked_until",
        ),
        sa.CheckConstraint(
            "char_length(btrim(reason)) BETWEEN 1 AND 500",
            name="ck_account_sanctions_reason",
        ),
    )
    op.create_index(
        "ix_account_sanctions_user_created",
        "account_sanctions",
        ["user_id", "created_at", "id"],
    )
    op.create_index(
        "ix_account_sanctions_user_type_locked_until",
        "account_sanctions",
        ["user_id", "type", "locked_until"],
    )
    op.create_index(
        "ux_account_sanctions_report_id",
        "account_sanctions",
        ["report_id"],
        unique=True,
    )
    op.create_index(
        "ix_account_sanctions_created_by",
        "account_sanctions",
        ["created_by"],
    )
    op.create_index(
        "ix_violation_reports_status_updated",
        "violation_reports",
        ["status", "updated_at", "id"],
    )
    op.create_index(
        "ix_violation_reports_reported_status_resolved",
        "violation_reports",
        ["reported_user_id", "status", "resolved_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_violation_reports_reported_status_resolved", table_name="violation_reports")
    op.drop_index("ix_violation_reports_status_updated", table_name="violation_reports")

    op.drop_index("ix_account_sanctions_created_by", table_name="account_sanctions")
    op.drop_index("ux_account_sanctions_report_id", table_name="account_sanctions")
    op.drop_index("ix_account_sanctions_user_type_locked_until", table_name="account_sanctions")
    op.drop_index("ix_account_sanctions_user_created", table_name="account_sanctions")
    op.drop_table("account_sanctions")
