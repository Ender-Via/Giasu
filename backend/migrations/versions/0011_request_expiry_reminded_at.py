"""Bổ sung thời điểm đã nhắc gia hạn tin tìm gia sư quá 30 ngày (FR-35)."""

import sqlalchemy as sa
from alembic import op

revision = "0011_request_expiry_reminded_at"
down_revision = "0010_recruitment_ooad_fields"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "tutor_requests",
        sa.Column("expiry_reminded_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_tutor_requests_recruiting_expiry_remind",
        "tutor_requests",
        ["expires_at", "id"],
        postgresql_where=sa.text("status = 'Recruiting' AND expiry_reminded_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_tutor_requests_recruiting_expiry_remind", table_name="tutor_requests")
    op.drop_column("tutor_requests", "expiry_reminded_at")
