"""Add superadmin role and system_audit_logs table for backoffice observability.

Revision ID: 014
Revises: 013
Create Date: 2026-12-13 20:25:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "014"
down_revision: str | None = "013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _jsonb_type() -> sa.JSON:
    return sa.JSON().with_variant(
        postgresql.JSONB(astext_type=sa.Text()), "postgresql"
    )


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_constraint("ck_users_role_valid", type_="check")
        batch_op.create_check_constraint(
            "ck_users_role_valid",
            "role IN ('superadmin', 'admin', 'teacher', 'student', 'parent')",
        )

    op.create_table(
        "system_audit_logs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column("level", sa.String(length=16), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "actor_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("actor_role", sa.String(length=20), nullable=True),
        sa.Column("target_type", sa.String(length=60), nullable=True),
        sa.Column("target_id", sa.String(length=100), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("details_json", _jsonb_type(), nullable=True),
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
            "level IN ('INFO', 'WARNING', 'ERROR')",
            name="ck_system_audit_logs_level_valid",
        ),
    )
    op.create_index(
        "ix_system_audit_logs_level",
        "system_audit_logs",
        ["level"],
    )
    op.create_index(
        "ix_system_audit_logs_category",
        "system_audit_logs",
        ["category"],
    )
    op.create_index(
        "ix_system_audit_logs_action",
        "system_audit_logs",
        ["action"],
    )
    op.create_index(
        "ix_system_audit_logs_actor_user_id",
        "system_audit_logs",
        ["actor_user_id"],
    )
    op.create_index(
        "ix_system_audit_logs_created_at",
        "system_audit_logs",
        ["created_at"],
    )
    op.create_index(
        "ix_system_audit_logs_level_category",
        "system_audit_logs",
        ["level", "category"],
    )


def downgrade() -> None:
    op.drop_index("ix_system_audit_logs_level_category", table_name="system_audit_logs")
    op.drop_index("ix_system_audit_logs_created_at", table_name="system_audit_logs")
    op.drop_index("ix_system_audit_logs_actor_user_id", table_name="system_audit_logs")
    op.drop_index("ix_system_audit_logs_action", table_name="system_audit_logs")
    op.drop_index("ix_system_audit_logs_category", table_name="system_audit_logs")
    op.drop_index("ix_system_audit_logs_level", table_name="system_audit_logs")
    op.drop_table("system_audit_logs")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_constraint("ck_users_role_valid", type_="check")
        batch_op.create_check_constraint(
            "ck_users_role_valid",
            "role IN ('admin', 'teacher', 'student', 'parent')",
        )
