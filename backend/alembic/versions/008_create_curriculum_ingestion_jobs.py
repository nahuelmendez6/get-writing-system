"""Create curriculum_ingestion_jobs table for curriculum ingestion (HW-BE-07).

Revision ID: 008
Revises: 007
Create Date: 2026-12-10 09:40:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "008"
down_revision: str | None = "007"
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
    empty_obj = _json_default("{}")
    empty_list = _json_default("[]")

    op.create_table(
        "curriculum_ingestion_jobs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("target_profile_code", sa.String(length=50), nullable=False),
        sa.Column(
            "mode",
            sa.String(length=20),
            server_default="create",
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=30),
            server_default="queued",
            nullable=False,
        ),
        sa.Column(
            "source_files_meta",
            jsonb,
            server_default=empty_list,
            nullable=False,
        ),
        sa.Column(
            "request_meta_json",
            jsonb,
            server_default=empty_obj,
            nullable=False,
        ),
        sa.Column("draft_json", jsonb, nullable=True),
        sa.Column("extraction_summary", jsonb, nullable=True),
        sa.Column(
            "warnings_json",
            jsonb,
            server_default=empty_list,
            nullable=False,
        ),
        sa.Column(
            "validation_errors",
            jsonb,
            server_default=empty_list,
            nullable=False,
        ),
        sa.Column("load_report_json", jsonb, nullable=True),
        sa.Column("model_used", sa.String(length=100), nullable=True),
        sa.Column("token_usage_json", jsonb, nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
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
            "mode IN ('create', 'update')",
            name="ck_curriculum_ingestion_jobs_mode_valid",
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'processing', 'ready_for_review', "
            "'published', 'failed')",
            name="ck_curriculum_ingestion_jobs_status_valid",
        ),
    )

    op.create_index(
        "ix_curriculum_ingestion_jobs_created_by",
        "curriculum_ingestion_jobs",
        ["created_by"],
    )
    op.create_index(
        "ix_curriculum_ingestion_jobs_target_profile_code",
        "curriculum_ingestion_jobs",
        ["target_profile_code"],
    )
    op.create_index(
        "ix_curriculum_ingestion_jobs_status",
        "curriculum_ingestion_jobs",
        ["status"],
    )
    op.create_index(
        "ix_curriculum_ingestion_jobs_profile_created",
        "curriculum_ingestion_jobs",
        ["target_profile_code", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_curriculum_ingestion_jobs_profile_created",
        table_name="curriculum_ingestion_jobs",
    )
    op.drop_index(
        "ix_curriculum_ingestion_jobs_status",
        table_name="curriculum_ingestion_jobs",
    )
    op.drop_index(
        "ix_curriculum_ingestion_jobs_target_profile_code",
        table_name="curriculum_ingestion_jobs",
    )
    op.drop_index(
        "ix_curriculum_ingestion_jobs_created_by",
        table_name="curriculum_ingestion_jobs",
    )
    op.drop_table("curriculum_ingestion_jobs")
