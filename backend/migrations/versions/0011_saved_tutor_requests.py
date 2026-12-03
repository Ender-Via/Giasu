"""Tin đã lưu và khóa khu vực để tìm, lọc tin (FR-07, FR-34)."""

import unicodedata

import sqlalchemy as sa
from alembic import op

revision = "0011_saved_tutor_requests"
down_revision = "0011_request_expiry_reminded_at"
branch_labels = None
depends_on = None


def _ward_key(value: str) -> str | None:
    # Cố định quy tắc FR-08 tại thời điểm chạy migration.
    decomposed = unicodedata.normalize("NFD", value.casefold().replace("đ", "d"))
    folded = "".join(char for char in decomposed if not unicodedata.combining(char))
    normalized = " ".join(folded.split())
    for prefix in ("phuong ", "xa ", "p."):
        if normalized.startswith(prefix):
            normalized = normalized.removeprefix(prefix).lstrip()
            break
    return normalized or None


def _backfill_wards() -> None:
    if op.get_context().as_sql:
        # Dùng hàm PostgreSQL dựng sẵn để bản SQL offline cũng backfill dấu tiếng Việt.
        op.execute(r"""
            UPDATE tutor_requests
            SET ward_key = NULLIF(
                regexp_replace(
                    btrim(regexp_replace(
                        lower(translate(
                            regexp_replace(normalize(ward, NFD), U&'[\0300-\036F]', '', 'g'),
                            'Đđ', 'dd'
                        )),
                        U&'[\0009-\000D\001C-\0020\0085\00A0\1680\2000-\200A\2028\2029\202F\205F\3000]+',
                        ' ', 'g'
                    )),
                    '^(phuong |xa |p[.] *)', ''
                ),
                ''
            )
            WHERE ward IS NOT NULL
        """)
        return
    conn = op.get_bind()
    requests = sa.table(
        "tutor_requests",
        sa.column("id", sa.Uuid()),
        sa.column("ward", sa.Text()),
        sa.column("ward_key", sa.Text()),
    )
    # Tính lại khóa cho tin đã có, bao gồm chuỗi tiếng Việt lưu ở dạng Unicode tổ hợp.
    source = sa.select(requests.c.id, requests.c.ward).where(requests.c.ward.is_not(None))
    update_key = (
        requests.update()
        .where(requests.c.id == sa.bindparam("request_id"))
        .values(ward_key=sa.bindparam("normalized"))
    )
    for batch in conn.execute(source).partitions(500):
        conn.execute(
            update_key,
            [{"request_id": row.id, "normalized": _ward_key(row.ward)} for row in batch],
        )


def upgrade() -> None:
    op.add_column("tutor_requests", sa.Column("ward_key", sa.Text(), nullable=True))
    _backfill_wards()
    op.create_index(
        "ix_tutor_requests_status_reviewed", "tutor_requests", ["status", "reviewed_at", "id"]
    )

    op.create_table(
        "saved_tutor_requests",
        sa.Column("tutor_id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("tutor_id", "request_id", name="pk_saved_tutor_requests"),
        sa.ForeignKeyConstraint(
            ["tutor_id"],
            ["tutors.user_id"],
            name="fk_saved_tutor_requests_tutor_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["tutor_requests.id"],
            name="fk_saved_tutor_requests_request_id",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ix_saved_tutor_requests_tutor_saved",
        "saved_tutor_requests",
        ["tutor_id", "saved_at", "request_id"],
    )
    op.create_index("ix_saved_tutor_requests_request_id", "saved_tutor_requests", ["request_id"])


def downgrade() -> None:
    op.drop_table("saved_tutor_requests")
    op.drop_index("ix_tutor_requests_status_reviewed", table_name="tutor_requests")
    op.drop_column("tutor_requests", "ward_key")
