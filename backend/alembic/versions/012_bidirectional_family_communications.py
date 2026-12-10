"""Create bidirectional teacher <-> parent communication tables.

Revision ID: 012
Revises: 011
Create Date: 2026-12-10 19:40:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "012"
down_revision: str | None = "011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "communication_threads",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "course_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("courses.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("scope", sa.String(length=20), nullable=False),
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("subject", sa.String(length=200), nullable=False),
        sa.Column(
            "created_by_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("last_message_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "scope IN ('course_group', 'individual')",
            name="ck_communication_threads_scope_valid",
        ),
    )
    op.create_index(
        "ix_communication_threads_course_id", "communication_threads", ["course_id"]
    )
    op.create_index(
        "ix_communication_threads_scope", "communication_threads", ["scope"]
    )
    op.create_index(
        "ix_communication_threads_student_id", "communication_threads", ["student_id"]
    )
    op.create_index(
        "ix_communication_threads_last_message_at",
        "communication_threads",
        ["last_message_at"],
    )
    op.create_index(
        "ix_communication_threads_course_last_msg",
        "communication_threads",
        ["course_id", "last_message_at"],
    )

    op.create_table(
        "communication_messages",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "thread_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("communication_threads.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "sender_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "visible_to_parent_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "send_email_copy",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_communication_messages_thread_id", "communication_messages", ["thread_id"]
    )
    op.create_index(
        "ix_communication_messages_sender_id", "communication_messages", ["sender_id"]
    )
    op.create_index(
        "ix_communication_messages_visible_to_parent_id",
        "communication_messages",
        ["visible_to_parent_id"],
    )
    op.create_index(
        "ix_communication_messages_thread_created",
        "communication_messages",
        ["thread_id", "created_at"],
    )

    op.create_table(
        "communication_read_receipts",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "thread_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("communication_threads.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("last_read_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "thread_id",
            "user_id",
            name="uq_communication_read_receipts_thread_user",
        ),
    )
    op.create_index(
        "ix_communication_read_receipts_thread_id",
        "communication_read_receipts",
        ["thread_id"],
    )
    op.create_index(
        "ix_communication_read_receipts_user_id",
        "communication_read_receipts",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_table("communication_read_receipts")
    op.drop_table("communication_messages")
    op.drop_table("communication_threads")
