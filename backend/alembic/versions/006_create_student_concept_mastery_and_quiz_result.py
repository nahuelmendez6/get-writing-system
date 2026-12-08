"""Create student_concept_mastery table and homework_packs.quiz_result_json (HW-BE-05).

Revision ID: 006
Revises: 005
Create Date: 2026-12-08 14:20:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "006"
down_revision: str | None = "005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _jsonb_type() -> sa.JSON:
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    jsonb = _jsonb_type()

    # 1. Create student_concept_mastery table
    op.create_table(
        "student_concept_mastery",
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
            "curriculum_item_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("curriculum_items.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "mastery_score",
            sa.Float(),
            server_default=sa.text("50.0"),
            nullable=False,
        ),
        sa.Column(
            "consecutive_correct",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "total_attempts",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "total_errors",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "interval_days",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
        ),
        sa.Column("next_review_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_practiced_at", sa.DateTime(timezone=True), nullable=True),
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
            "student_id",
            "curriculum_item_id",
            name="uq_student_concept_mastery_student_item",
        ),
        sa.CheckConstraint(
            "mastery_score >= 0.0 AND mastery_score <= 100.0",
            name="ck_student_concept_mastery_score_range",
        ),
        sa.CheckConstraint(
            "consecutive_correct >= 0",
            name="ck_student_concept_mastery_consecutive_non_negative",
        ),
        sa.CheckConstraint(
            "total_attempts >= 0 AND total_errors >= 0",
            name="ck_student_concept_mastery_counts_non_negative",
        ),
        sa.CheckConstraint(
            "interval_days >= 1",
            name="ck_student_concept_mastery_interval_positive",
        ),
    )
    op.create_index(
        "ix_student_concept_mastery_student_id",
        "student_concept_mastery",
        ["student_id"],
    )
    op.create_index(
        "ix_student_concept_mastery_curriculum_item_id",
        "student_concept_mastery",
        ["curriculum_item_id"],
    )
    op.create_index(
        "ix_student_concept_mastery_next_review_at",
        "student_concept_mastery",
        ["next_review_at"],
    )
    op.create_index(
        "ix_student_concept_mastery_student_due",
        "student_concept_mastery",
        ["student_id", "next_review_at", "mastery_score"],
    )

    # 2. Add nullable quiz_result_json to homework_packs for Friday Mini-Quiz outcomes
    op.add_column(
        "homework_packs",
        sa.Column("quiz_result_json", jsonb, nullable=True),
    )


def downgrade() -> None:
    op.drop_column("homework_packs", "quiz_result_json")

    op.drop_index(
        "ix_student_concept_mastery_student_due",
        table_name="student_concept_mastery",
    )
    op.drop_index(
        "ix_student_concept_mastery_next_review_at",
        table_name="student_concept_mastery",
    )
    op.drop_index(
        "ix_student_concept_mastery_curriculum_item_id",
        table_name="student_concept_mastery",
    )
    op.drop_index(
        "ix_student_concept_mastery_student_id",
        table_name="student_concept_mastery",
    )
    op.drop_table("student_concept_mastery")
