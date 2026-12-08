"""Tạo bảng kỳ học phí và giao dịch thanh toán (FR-24, FR-25, FR-26, BR-17, BR-18)."""

import sqlalchemy as sa
from alembic import op

revision = "0020_tuition_invoices"
down_revision = "0019_progress_reports"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tuition_invoices",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("roadmap_id", sa.Uuid(), nullable=False),
        sa.Column("period_month", sa.Date(), nullable=False),
        sa.Column("session_count", sa.Integer(), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="Unpaid"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_tuition_invoices"),
        sa.ForeignKeyConstraint(
            ["roadmap_id"],
            ["learning_roadmaps.id"],
            name="fk_tuition_invoices_roadmap_id",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "roadmap_id", "period_month", name="uq_tuition_invoices_roadmap_period"
        ),
        sa.CheckConstraint("session_count >= 1", name="ck_tuition_invoices_session_count"),
        sa.CheckConstraint("amount >= 0", name="ck_tuition_invoices_amount"),
        sa.CheckConstraint("due_date > period_month", name="ck_tuition_invoices_due_date"),
        sa.CheckConstraint(
            "status IN ('Unpaid', 'Overdue', 'Paid')", name="ck_tuition_invoices_status"
        ),
        sa.CheckConstraint(
            "EXTRACT(DAY FROM period_month) = 1", name="ck_tuition_invoices_period_day"
        ),
    )
    op.create_index(
        "ix_tuition_invoices_status_due_date",
        "tuition_invoices",
        ["status", "due_date"],
    )
    op.create_index(
        "ix_tuition_invoices_roadmap_period",
        "tuition_invoices",
        ["roadmap_id", "period_month", "created_at", "id"],
    )

    op.create_table(
        "payments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("invoice_id", sa.Uuid(), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("method", sa.Text(), nullable=False),
        sa.Column("transaction_code", sa.Text(), nullable=True),
        sa.Column("recorded_by", sa.Uuid(), nullable=False),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("confirmed_by_tutor_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_payments"),
        sa.ForeignKeyConstraint(
            ["invoice_id"],
            ["tuition_invoices.id"],
            name="fk_payments_invoice_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by"],
            ["users.id"],
            name="fk_payments_recorded_by",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("invoice_id", name="uq_payments_invoice_id"),
        sa.CheckConstraint("amount >= 0", name="ck_payments_amount"),
        sa.CheckConstraint("method IN ('Cash', 'BankTransfer')", name="ck_payments_method"),
        sa.CheckConstraint(
            "transaction_code IS NULL OR length(trim(transaction_code)) BETWEEN 1 AND 100",
            name="ck_payments_transaction_code",
        ),
        sa.CheckConstraint(
            "method <> 'BankTransfer' OR "
            "(transaction_code IS NOT NULL AND length(trim(transaction_code)) BETWEEN 1 AND 100)",
            name="ck_payments_bank_transfer_code",
        ),
    )
    op.create_index("ix_payments_recorded_by", "payments", ["recorded_by"])


def downgrade() -> None:
    op.drop_index("ix_payments_recorded_by", table_name="payments")
    op.drop_table("payments")
    op.drop_index("ix_tuition_invoices_roadmap_period", table_name="tuition_invoices")
    op.drop_index("ix_tuition_invoices_status_due_date", table_name="tuition_invoices")
    op.drop_table("tuition_invoices")
