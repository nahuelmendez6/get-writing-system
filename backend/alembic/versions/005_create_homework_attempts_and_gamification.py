"""Create homework_attempts and student_gamification_stats tables for HW-BE-04.

Revision ID: 005
Revises: 004
Create Date: 2026-12-08 12:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "005"
down_revision: str | None = "004"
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
    empty_obj_default = _json_default("{}")
    empty_arr_default = _json_default("[]")

    # 1. Create homework_attempts table
    op.create_table(
        "homework_attempts",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "pack_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("homework_packs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("exercise_id", sa.String(length=64), nullable=False),
        sa.Column(
            "curriculum_item_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("curriculum_items.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "student_answer_json",
            jsonb,
            server_default=empty_obj_default,
            nullable=False,
        ),
        sa.Column("is_correct", sa.Boolean(), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column(
            "response_time_ms",
            sa.Integer(),
            server_default=sa.text("0"),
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
        sa.UniqueConstraint(
            "pack_id",
            "exercise_id",
            "attempt_number",
            name="uq_homework_attempts_pack_exercise_attempt",
        ),
        sa.CheckConstraint(
            "attempt_number IN (1, 2)",
            name="ck_homework_attempts_attempt_number_valid",
        ),
        sa.CheckConstraint(
            "response_time_ms >= 0",
            name="ck_homework_attempts_response_time_non_negative",
        ),
    )
    op.create_index("ix_homework_attempts_pack_id", "homework_attempts", ["pack_id"])
    op.create_index(
        "ix_homework_attempts_curriculum_item_id",
        "homework_attempts",
        ["curriculum_item_id"],
    )
    op.create_index(
        "ix_homework_attempts_pack_exercise",
        "homework_attempts",
        ["pack_id", "exercise_id"],
    )

    # 2. Create student_gamification_stats table
    op.create_table(
        "student_gamification_stats",
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "current_streak",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "longest_streak",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "total_stars",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "badges_json",
            jsonb,
            server_default=empty_arr_default,
            nullable=False,
        ),
        sa.Column("last_practice_date", sa.Date(), nullable=True),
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
            "current_streak >= 0",
            name="ck_student_gamification_current_streak_non_negative",
        ),
        sa.CheckConstraint(
            "longest_streak >= 0",
            name="ck_student_gamification_longest_streak_non_negative",
        ),
        sa.CheckConstraint(
            "total_stars >= 0",
            name="ck_student_gamification_total_stars_non_negative",
        ),
    )


def downgrade() -> None:
    op.drop_table("student_gamification_stats")

    op.drop_index("ix_homework_attempts_pack_exercise", table_name="homework_attempts")
    op.drop_index(
        "ix_homework_attempts_curriculum_item_id", table_name="homework_attempts"
    )
    op.drop_index("ix_homework_attempts_pack_id", table_name="homework_attempts")
    op.drop_table("homework_attempts")
