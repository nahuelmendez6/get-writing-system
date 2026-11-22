"""Create token_usage_records, token_budget_configs, and token_alert_logs tables.

Revision ID: 002
Revises: 001
Create Date: 2026-11-22 15:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "002"
down_revision: str | None = "001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Create token_usage_records table
    op.create_table(
        "token_usage_records",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column("submission_id", sa.String(length=100), nullable=True),
        sa.Column(
            "operation_type",
            sa.String(length=50),
            server_default=sa.text("'writing_evaluation'"),
            nullable=False,
        ),
        sa.Column(
            "provider",
            sa.String(length=50),
            server_default=sa.text("'openai'"),
            nullable=False,
        ),
        sa.Column(
            "model_name",
            sa.String(length=100),
            server_default=sa.text("'gpt-4o'"),
            nullable=False,
        ),
        sa.Column(
            "prompt_tokens",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "completion_tokens",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "total_tokens",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "estimated_cost_usd",
            sa.Float(),
            server_default=sa.text("0.0"),
            nullable=False,
        ),
        sa.Column(
            "metadata_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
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
        "ix_token_usage_records_submission_id",
        "token_usage_records",
        ["submission_id"],
        unique=False,
    )
    op.create_index(
        "ix_token_usage_records_operation_type",
        "token_usage_records",
        ["operation_type"],
        unique=False,
    )
    op.create_index(
        "ix_token_usage_records_created_at",
        "token_usage_records",
        ["created_at"],
        unique=False,
    )

    # 2. Create token_budget_configs table
    op.create_table(
        "token_budget_configs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "name",
            sa.String(length=100),
            server_default=sa.text("'default'"),
            nullable=False,
        ),
        sa.Column(
            "period",
            sa.String(length=20),
            server_default=sa.text("'monthly'"),
            nullable=False,
        ),
        sa.Column(
            "max_budget_usd",
            sa.Float(),
            server_default=sa.text("50.0"),
            nullable=False,
        ),
        sa.Column(
            "warning_threshold_pct",
            sa.Float(),
            server_default=sa.text("80.0"),
            nullable=False,
        ),
        sa.Column(
            "critical_threshold_pct",
            sa.Float(),
            server_default=sa.text("100.0"),
            nullable=False,
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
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

    # 3. Create token_alert_logs table
    op.create_table(
        "token_alert_logs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "budget_config_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("token_budget_configs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("alert_level", sa.String(length=20), nullable=False),
        sa.Column("current_spend_usd", sa.Float(), nullable=False),
        sa.Column("budget_limit_usd", sa.Float(), nullable=False),
        sa.Column("percentage_used", sa.Float(), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "is_acknowledged",
            sa.Boolean(),
            server_default=sa.text("false"),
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
        "ix_token_alert_logs_budget_config_id",
        "token_alert_logs",
        ["budget_config_id"],
        unique=False,
    )
    op.create_index(
        "ix_token_alert_logs_created_at",
        "token_alert_logs",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_token_alert_logs_created_at", table_name="token_alert_logs")
    op.drop_index(
        "ix_token_alert_logs_budget_config_id", table_name="token_alert_logs"
    )
    op.drop_table("token_alert_logs")

    op.drop_table("token_budget_configs")

    op.drop_index(
        "ix_token_usage_records_created_at", table_name="token_usage_records"
    )
    op.drop_index(
        "ix_token_usage_records_operation_type", table_name="token_usage_records"
    )
    op.drop_index(
        "ix_token_usage_records_submission_id", table_name="token_usage_records"
    )
    op.drop_table("token_usage_records")
