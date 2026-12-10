"""Add hint_language to curriculum_profiles and widen attempt_number to 1..3.

Revision ID: 010
Revises: 009
Create Date: 2026-12-10 19:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "010"
down_revision: str | None = "009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("curriculum_profiles") as batch_op:
        batch_op.add_column(
            sa.Column(
                "hint_language",
                sa.String(length=20),
                server_default="es",
                nullable=False,
            )
        )
        batch_op.create_check_constraint(
            "ck_curriculum_profiles_hint_language_valid",
            "hint_language IN ('es', 'en', 'bilingual')",
        )

    with op.batch_alter_table("homework_attempts") as batch_op:
        batch_op.drop_constraint(
            "ck_homework_attempts_attempt_number_valid", type_="check"
        )
        batch_op.create_check_constraint(
            "ck_homework_attempts_attempt_number_valid",
            "attempt_number >= 1 AND attempt_number <= 3",
        )


def downgrade() -> None:
    with op.batch_alter_table("homework_attempts") as batch_op:
        batch_op.drop_constraint(
            "ck_homework_attempts_attempt_number_valid", type_="check"
        )
        batch_op.create_check_constraint(
            "ck_homework_attempts_attempt_number_valid",
            "attempt_number IN (1, 2)",
        )

    with op.batch_alter_table("curriculum_profiles") as batch_op:
        batch_op.drop_constraint(
            "ck_curriculum_profiles_hint_language_valid", type_="check"
        )
        batch_op.drop_column("hint_language")
