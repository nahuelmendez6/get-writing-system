"""Unify festivities & vacations with dynamic season_tag / period_type slugs.

Revision ID: 017
Revises: 016
Create Date: 2026-12-18 08:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "017"
down_revision: str | None = "016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("curriculum_units") as batch_op:
        batch_op.drop_constraint(
            "ck_curriculum_units_season_tag_valid", type_="check"
        )
        batch_op.alter_column(
            "season_tag",
            existing_type=sa.String(length=20),
            type_=sa.String(length=40),
            existing_nullable=True,
        )
        batch_op.create_check_constraint(
            "ck_curriculum_units_season_tag_valid",
            "season_tag IS NULL OR (length(trim(season_tag)) >= 2 AND season_tag = lower(season_tag))",
        )

    with op.batch_alter_table("seasonal_homework_plans") as batch_op:
        batch_op.drop_constraint(
            "ck_seasonal_homework_plans_period_valid", type_="check"
        )
        batch_op.alter_column(
            "period_type",
            existing_type=sa.String(length=20),
            type_=sa.String(length=40),
            existing_nullable=False,
        )
        batch_op.create_check_constraint(
            "ck_seasonal_homework_plans_period_valid",
            "length(trim(period_type)) >= 2 AND period_type = lower(period_type)",
        )

    # Normalize existing curriculum_units rows cleanly:
    # 1. Halloween festivity units -> term=1, season_tag='halloween'
    op.execute(
        sa.text(
            "UPDATE curriculum_units "
            "SET unit_type = 'festivity', term = 1, season_tag = 'halloween' "
            "WHERE lower(title) LIKE '%halloween%' OR lower(code) LIKE '%halloween%'"
        )
    )
    # 2. Christmas festivity units -> term=1, season_tag='christmas'
    op.execute(
        sa.text(
            "UPDATE curriculum_units "
            "SET unit_type = 'festivity', term = 1, season_tag = 'christmas' "
            "WHERE lower(title) LIKE '%christmas%' OR lower(title) LIKE '%navidad%' "
            "OR lower(code) LIKE '%xmas%' OR lower(code) LIKE '%christmas%'"
        )
    )
    # 3. Easter festivity units -> term=2, season_tag='easter'
    op.execute(
        sa.text(
            "UPDATE curriculum_units "
            "SET unit_type = 'festivity', term = 2, season_tag = 'easter' "
            "WHERE lower(title) LIKE '%easter%' OR lower(title) LIKE '%pascua%' "
            "OR lower(code) LIKE '%easter%'"
        )
    )
    # 4. Summer review units -> term=4, season_tag='summer'
    op.execute(
        sa.text(
            "UPDATE curriculum_units "
            "SET term = 4, season_tag = 'summer' "
            "WHERE unit_type = 'summer_review'"
        )
    )
    # 5. Regular non-seasonal units must never remain in Term 4 (Summer)
    op.execute(
        sa.text(
            "UPDATE curriculum_units "
            "SET term = 3, season_tag = NULL "
            "WHERE unit_type IN ('book', 'bridging', 'phonics') AND (term = 4 OR season_tag IS NOT NULL)"
        )
    )


def downgrade() -> None:
    # Coerce any non-legacy tags back before re-applying strict 3-value constraints
    op.execute(
        sa.text(
            "UPDATE curriculum_units SET season_tag = NULL "
            "WHERE season_tag IS NOT NULL AND season_tag NOT IN ('christmas', 'easter', 'summer')"
        )
    )
    op.execute(
        sa.text(
            "UPDATE seasonal_homework_plans SET period_type = 'christmas' "
            "WHERE period_type NOT IN ('christmas', 'easter', 'summer')"
        )
    )

    with op.batch_alter_table("seasonal_homework_plans") as batch_op:
        batch_op.drop_constraint(
            "ck_seasonal_homework_plans_period_valid", type_="check"
        )
        batch_op.alter_column(
            "period_type",
            existing_type=sa.String(length=40),
            type_=sa.String(length=20),
            existing_nullable=False,
        )
        batch_op.create_check_constraint(
            "ck_seasonal_homework_plans_period_valid",
            "period_type IN ('christmas', 'easter', 'summer')",
        )

    with op.batch_alter_table("curriculum_units") as batch_op:
        batch_op.drop_constraint(
            "ck_curriculum_units_season_tag_valid", type_="check"
        )
        batch_op.alter_column(
            "season_tag",
            existing_type=sa.String(length=40),
            type_=sa.String(length=20),
            existing_nullable=True,
        )
        batch_op.create_check_constraint(
            "ck_curriculum_units_season_tag_valid",
            "season_tag IS NULL OR season_tag IN ('christmas', 'easter', 'summer')",
        )
