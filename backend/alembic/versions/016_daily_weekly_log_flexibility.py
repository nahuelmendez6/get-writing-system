"""Add day-by-day marking and progressive publishing support to weekly_class_logs.

Revision ID: 016
Revises: 015
Create Date: 2026-12-17 22:45:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "016"
down_revision: str | None = "015"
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
    empty_dict = _json_default("{}")

    with op.batch_alter_table("weekly_class_logs") as batch_op:
        batch_op.add_column(
            sa.Column(
                "published_days_json",
                jsonb,
                server_default=empty_list,
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "day_notes_json",
                jsonb,
                server_default=empty_dict,
                nullable=False,
            )
        )

    # Backfill existing published weekly logs to full week [1, 2, 3, 4, 5]
    dialect_name = op.get_bind().dialect.name
    if dialect_name == "postgresql":
        op.execute(
            sa.text(
                "UPDATE weekly_class_logs "
                "SET published_days_json = '[1, 2, 3, 4, 5]'::jsonb "
                "WHERE status = 'published'"
            )
        )
    else:
        op.execute(
            sa.text(
                "UPDATE weekly_class_logs "
                "SET published_days_json = '[1, 2, 3, 4, 5]' "
                "WHERE status = 'published'"
            )
        )

    with op.batch_alter_table("weekly_log_items") as batch_op:
        batch_op.drop_constraint("uq_weekly_log_items_log_item", type_="unique")
        batch_op.add_column(sa.Column("day_index", sa.Integer(), nullable=True))
        batch_op.create_check_constraint(
            "ck_weekly_log_items_day_index_range",
            "day_index IS NULL OR (day_index >= 1 AND day_index <= 5)",
        )
        batch_op.create_index("ix_weekly_log_items_day_index", ["day_index"])

    op.create_index(
        "uq_weekly_log_items_log_item_week",
        "weekly_log_items",
        ["weekly_log_id", "curriculum_item_id"],
        unique=True,
        sqlite_where=sa.text("day_index IS NULL"),
        postgresql_where=sa.text("day_index IS NULL"),
    )
    op.create_index(
        "uq_weekly_log_items_log_item_day",
        "weekly_log_items",
        ["weekly_log_id", "curriculum_item_id", "day_index"],
        unique=True,
        sqlite_where=sa.text("day_index IS NOT NULL"),
        postgresql_where=sa.text("day_index IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_weekly_log_items_log_item_day", table_name="weekly_log_items")
    op.drop_index("uq_weekly_log_items_log_item_week", table_name="weekly_log_items")

    with op.batch_alter_table("weekly_log_items") as batch_op:
        batch_op.drop_index("ix_weekly_log_items_day_index")
        batch_op.drop_constraint(
            "ck_weekly_log_items_day_index_range", type_="check"
        )
        batch_op.drop_column("day_index")
        batch_op.create_unique_constraint(
            "uq_weekly_log_items_log_item",
            ["weekly_log_id", "curriculum_item_id"],
        )

    with op.batch_alter_table("weekly_class_logs") as batch_op:
        batch_op.drop_column("day_notes_json")
        batch_op.drop_column("published_days_json")
