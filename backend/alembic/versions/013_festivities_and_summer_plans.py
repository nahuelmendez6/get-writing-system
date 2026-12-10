"""Add festivity/summer unit types, term 4, season_tag, and seasonal_homework_plans.

Revision ID: 013
Revises: 012
Create Date: 2026-12-10 20:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "013"
down_revision: str | None = "012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _jsonb_type() -> sa.JSON:
    return sa.JSON().with_variant(
        postgresql.JSONB(astext_type=sa.Text()), "postgresql"
    )


def _json_default(literal: str) -> sa.TextClause:
    dialect_name = op.get_bind().dialect.name
    if dialect_name == "postgresql":
        return sa.text(f"'{literal}'::jsonb")
    return sa.text(f"'{literal}'")


def upgrade() -> None:
    jsonb = _jsonb_type()
    empty_list = _json_default("[]")

    with op.batch_alter_table("curriculum_units") as batch_op:
        batch_op.drop_constraint("ck_curriculum_units_unit_type_valid", type_="check")
        batch_op.drop_constraint("ck_curriculum_units_term_range", type_="check")
        batch_op.add_column(sa.Column("season_tag", sa.String(length=20), nullable=True))
        batch_op.create_check_constraint(
            "ck_curriculum_units_unit_type_valid",
            "unit_type IN ('book', 'bridging', 'phonics', 'festivity', 'summer_review')",
        )
        batch_op.create_check_constraint(
            "ck_curriculum_units_term_range",
            "term >= 1 AND term <= 4",
        )
        batch_op.create_check_constraint(
            "ck_curriculum_units_season_tag_valid",
            "season_tag IS NULL OR season_tag IN ('christmas', 'easter', 'summer')",
        )
        batch_op.create_index("ix_curriculum_units_season_tag", ["season_tag"])

    op.create_table(
        "seasonal_homework_plans",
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
            nullable=True,
        ),
        sa.Column(
            "curriculum_profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("curriculum_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("period_type", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column(
            "curriculum_item_ids_json",
            jsonb,
            server_default=empty_list,
            nullable=False,
        ),
        sa.Column("total_sessions", sa.Integer(), server_default="5", nullable=False),
        sa.Column(
            "is_published",
            sa.Boolean(),
            server_default=sa.true(),
            nullable=False,
        ),
        sa.Column(
            "open_for_pre_enrolled",
            sa.Boolean(),
            server_default=sa.true(),
            nullable=False,
        ),
        sa.Column("available_from", sa.Date(), nullable=True),
        sa.Column("available_until", sa.Date(), nullable=True),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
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
        sa.CheckConstraint(
            "period_type IN ('christmas', 'easter', 'summer')",
            name="ck_seasonal_homework_plans_period_valid",
        ),
        sa.CheckConstraint(
            "total_sessions >= 1 AND total_sessions <= 30",
            name="ck_seasonal_homework_plans_sessions_range",
        ),
    )
    op.create_index(
        "ix_seasonal_homework_plans_course_id",
        "seasonal_homework_plans",
        ["course_id"],
    )
    op.create_index(
        "ix_seasonal_homework_plans_curriculum_profile_id",
        "seasonal_homework_plans",
        ["curriculum_profile_id"],
    )
    op.create_index(
        "ix_seasonal_plans_profile_period_pub",
        "seasonal_homework_plans",
        ["curriculum_profile_id", "period_type", "is_published"],
    )

    with op.batch_alter_table("homework_packs") as batch_op:
        batch_op.add_column(
            sa.Column(
                "seasonal_plan_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey(
                    "seasonal_homework_plans.id",
                    name="fk_homework_packs_seasonal_plan_id",
                    ondelete="SET NULL",
                ),
                nullable=True,
            )
        )
        batch_op.create_index(
            "ix_homework_packs_seasonal_plan_id", ["seasonal_plan_id"]
        )


def downgrade() -> None:
    with op.batch_alter_table("homework_packs") as batch_op:
        batch_op.drop_index("ix_homework_packs_seasonal_plan_id")
        batch_op.drop_column("seasonal_plan_id")

    op.drop_table("seasonal_homework_plans")

    with op.batch_alter_table("curriculum_units") as batch_op:
        batch_op.drop_index("ix_curriculum_units_season_tag")
        batch_op.drop_constraint("ck_curriculum_units_season_tag_valid", type_="check")
        batch_op.drop_constraint("ck_curriculum_units_term_range", type_="check")
        batch_op.drop_constraint("ck_curriculum_units_unit_type_valid", type_="check")
        batch_op.drop_column("season_tag")
        batch_op.create_check_constraint(
            "ck_curriculum_units_unit_type_valid",
            "unit_type IN ('book', 'bridging', 'phonics')",
        )
        batch_op.create_check_constraint(
            "ck_curriculum_units_term_range",
            "term >= 1 AND term <= 3",
        )
