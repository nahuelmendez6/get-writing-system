"""Create homework_packs and weekly_access_tokens tables for HW-BE-03.

Revision ID: 004
Revises: 003
Create Date: 2026-12-08 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "004"
down_revision: str | None = "003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _jsonb_type() -> sa.JSON:
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def _json_default(literal: str) -> sa.TextClause:
    dialect_name = op.get_bind().dialect.name
    if dialect_name == "postgresql":
        return sa.text(f"'{literal}'::jsonb")
    return sa.text(f"'{literal}'")


def upgrade() -> None:
    jsonb = _jsonb_type()
    empty_arr_default = _json_default("[]")

    # 1. Create homework_packs table
    op.create_table(
        "homework_packs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "weekly_log_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("weekly_class_logs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("pack_type", sa.String(length=20), nullable=False),
        sa.Column("day_index", sa.Integer(), nullable=False),
        sa.Column("target_date", sa.Date(), nullable=False),
        sa.Column("band_snapshot", sa.String(length=20), nullable=False),
        sa.Column(
            "pack_title",
            sa.String(length=200),
            server_default="",
            nullable=False,
        ),
        sa.Column(
            "estimated_minutes",
            sa.Integer(),
            server_default=sa.text("10"),
            nullable=False,
        ),
        sa.Column(
            "exercises_json",
            jsonb,
            server_default=empty_arr_default,
            nullable=False,
        ),
        sa.Column("prompt_version", sa.String(length=50), nullable=True),
        sa.Column("model_used", sa.String(length=100), nullable=True),
        sa.Column("token_usage_json", jsonb, nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="pending",
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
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
            "weekly_log_id",
            "student_id",
            "day_index",
            name="uq_homework_packs_log_student_day",
        ),
        sa.CheckConstraint(
            "pack_type IN ('daily', 'friday_quiz', 'phonics')",
            name="ck_homework_packs_pack_type_valid",
        ),
        sa.CheckConstraint(
            "day_index >= 1 AND day_index <= 5",
            name="ck_homework_packs_day_index_range",
        ),
        sa.CheckConstraint(
            "band_snapshot IN ('support', 'core', 'plus')",
            name="ck_homework_packs_band_snapshot_valid",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'ready', 'in_progress', 'completed', 'failed')",
            name="ck_homework_packs_status_valid",
        ),
        sa.CheckConstraint(
            "estimated_minutes > 0",
            name="ck_homework_packs_estimated_minutes_positive",
        ),
    )
    op.create_index("ix_homework_packs_student_id", "homework_packs", ["student_id"])
    op.create_index(
        "ix_homework_packs_weekly_log_id", "homework_packs", ["weekly_log_id"]
    )
    op.create_index("ix_homework_packs_pack_type", "homework_packs", ["pack_type"])
    op.create_index("ix_homework_packs_target_date", "homework_packs", ["target_date"])
    op.create_index("ix_homework_packs_status", "homework_packs", ["status"])
    op.create_index(
        "ix_homework_packs_student_target_date",
        "homework_packs",
        ["student_id", "target_date"],
    )
    op.create_index(
        "ix_homework_packs_weekly_log_status",
        "homework_packs",
        ["weekly_log_id", "status"],
    )

    # 2. Create weekly_access_tokens table
    op.create_table(
        "weekly_access_tokens",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "weekly_log_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("weekly_class_logs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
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
            "weekly_log_id",
            "student_id",
            name="uq_weekly_access_tokens_log_student",
        ),
    )
    op.create_index(
        "ix_weekly_access_tokens_student_id",
        "weekly_access_tokens",
        ["student_id"],
    )
    op.create_index(
        "ix_weekly_access_tokens_weekly_log_id",
        "weekly_access_tokens",
        ["weekly_log_id"],
    )
    op.create_index(
        "ix_weekly_access_tokens_token_hash",
        "weekly_access_tokens",
        ["token_hash"],
        unique=True,
    )
    op.create_index(
        "ix_weekly_access_tokens_student_expires",
        "weekly_access_tokens",
        ["student_id", "expires_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_weekly_access_tokens_student_expires", table_name="weekly_access_tokens"
    )
    op.drop_index(
        "ix_weekly_access_tokens_token_hash", table_name="weekly_access_tokens"
    )
    op.drop_index(
        "ix_weekly_access_tokens_weekly_log_id", table_name="weekly_access_tokens"
    )
    op.drop_index(
        "ix_weekly_access_tokens_student_id", table_name="weekly_access_tokens"
    )
    op.drop_table("weekly_access_tokens")

    op.drop_index("ix_homework_packs_weekly_log_status", table_name="homework_packs")
    op.drop_index("ix_homework_packs_student_target_date", table_name="homework_packs")
    op.drop_index("ix_homework_packs_status", table_name="homework_packs")
    op.drop_index("ix_homework_packs_target_date", table_name="homework_packs")
    op.drop_index("ix_homework_packs_pack_type", table_name="homework_packs")
    op.drop_index("ix_homework_packs_weekly_log_id", table_name="homework_packs")
    op.drop_index("ix_homework_packs_student_id", table_name="homework_packs")
    op.drop_table("homework_packs")
