"""Thêm tham chiếu ảnh đại diện của gia sư."""

import sqlalchemy as sa
from alembic import op

revision = "0024_tutor_avatar"
down_revision = "0023_list_query_indexes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tutors", sa.Column("avatar_file_ref", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("tutors", "avatar_file_ref")
