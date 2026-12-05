"""Lý do quyết định và ràng buộc chỉ nhận một ứng viên mỗi tin (FR-11 đến FR-13)."""

import sqlalchemy as sa
from alembic import op

revision = "0012_candidate_selection"
down_revision = "0011_saved_tutor_requests"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tutor_applications", sa.Column("decision_reason", sa.Text(), nullable=True))
    op.create_check_constraint(
        "ck_tutor_applications_decision_reason",
        "tutor_applications",
        "decision_reason IS NULL OR char_length(decision_reason) BETWEEN 1 AND 500",
    )
    op.create_index(
        "ux_tutor_applications_request_hired",
        "tutor_applications",
        ["request_id"],
        unique=True,
        postgresql_where=sa.text("status = 'Hired'"),
    )


def downgrade() -> None:
    op.drop_index("ux_tutor_applications_request_hired", table_name="tutor_applications")
    op.drop_constraint("ck_tutor_applications_decision_reason", "tutor_applications", type_="check")
    op.drop_column("tutor_applications", "decision_reason")
