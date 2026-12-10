"""Flexibilize homework_packs for individual reinforcement, festivities & summer review.

Revision ID: 011
Revises: 010
Create Date: 2026-12-10 19:20:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "011"
down_revision: str | None = "010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("homework_packs") as batch_op:
        batch_op.drop_constraint("uq_homework_packs_log_student_day", type_="unique")
        batch_op.drop_constraint("ck_homework_packs_pack_type_valid", type_="check")
        batch_op.drop_constraint("ck_homework_packs_day_index_range", type_="check")
        batch_op.alter_column(
            "weekly_log_id",
            existing_type=postgresql.UUID(as_uuid=True),
            nullable=True,
        )
        batch_op.add_column(
            sa.Column(
                "course_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey(
                    "courses.id",
                    name="fk_homework_packs_course_id",
                    ondelete="CASCADE",
                ),
                nullable=True,
            )
        )
        batch_op.add_column(
            sa.Column(
                "assignment_source",
                sa.String(length=30),
                server_default="weekly_log",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "assigned_by_teacher_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey(
                    "users.id",
                    name="fk_homework_packs_assigned_by_teacher_id",
                    ondelete="SET NULL",
                ),
                nullable=True,
            )
        )
        batch_op.add_column(sa.Column("teacher_note", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("due_date", sa.Date(), nullable=True))
        batch_op.create_check_constraint(
            "ck_homework_packs_pack_type_valid",
            "pack_type IN ('daily', 'friday_quiz', 'phonics', "
            "'reinforcement', 'festivity', 'summer_review')",
        )
        batch_op.create_check_constraint(
            "ck_homework_packs_day_index_range",
            "day_index >= 1 AND day_index <= 30",
        )
        batch_op.create_index("ix_homework_packs_course_id", ["course_id"])
        batch_op.create_index(
            "ix_homework_packs_student_source",
            ["student_id", "assignment_source"],
        )

    op.create_index(
        "uq_homework_packs_log_student_day",
        "homework_packs",
        ["weekly_log_id", "student_id", "day_index"],
        unique=True,
        sqlite_where=sa.text("weekly_log_id IS NOT NULL"),
        postgresql_where=sa.text("weekly_log_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_homework_packs_log_student_day", table_name="homework_packs")
    with op.batch_alter_table("homework_packs") as batch_op:
        batch_op.drop_index("ix_homework_packs_student_source")
        batch_op.drop_index("ix_homework_packs_course_id")
        batch_op.drop_constraint("ck_homework_packs_day_index_range", type_="check")
        batch_op.drop_constraint("ck_homework_packs_pack_type_valid", type_="check")
        batch_op.drop_column("due_date")
        batch_op.drop_column("teacher_note")
        batch_op.drop_column("assigned_by_teacher_id")
        batch_op.drop_column("assignment_source")
        batch_op.drop_column("course_id")
        batch_op.alter_column(
            "weekly_log_id",
            existing_type=postgresql.UUID(as_uuid=True),
            nullable=False,
        )
        batch_op.create_check_constraint(
            "ck_homework_packs_pack_type_valid",
            "pack_type IN ('daily', 'friday_quiz', 'phonics')",
        )
        batch_op.create_check_constraint(
            "ck_homework_packs_day_index_range",
            "day_index >= 1 AND day_index <= 5",
        )
        batch_op.create_unique_constraint(
            "uq_homework_packs_log_student_day",
            ["weekly_log_id", "student_id", "day_index"],
        )
