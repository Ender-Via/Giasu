"""Tạo bảng hội thoại và tin nhắn chat theo phiếu ứng tuyển (FR-14)."""

import sqlalchemy as sa
from alembic import op

revision = "0011_chat_conversations_messages"
down_revision = "0010_recruitment_ooad_fields"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conversations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("application_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_conversations"),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["tutor_applications.id"],
            name="fk_conversations_application_id",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ux_conversations_application_id",
        "conversations",
        ["application_id"],
        unique=True,
    )

    op.create_table(
        "messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("sender_id", sa.Uuid(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_messages"),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
            name="fk_messages_conversation_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["sender_id"],
            ["users.id"],
            name="fk_messages_sender_id",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "char_length(btrim(content)) BETWEEN 1 AND 2000",
            name="ck_messages_content",
        ),
    )
    op.create_index(
        "ix_messages_conversation_sent_at",
        "messages",
        ["conversation_id", "sent_at", "id"],
    )
    op.create_index(
        "ix_messages_sender_id",
        "messages",
        ["sender_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_messages_sender_id", table_name="messages")
    op.drop_index("ix_messages_conversation_sent_at", table_name="messages")
    op.drop_table("messages")

    op.drop_index("ux_conversations_application_id", table_name="conversations")
    op.drop_table("conversations")
