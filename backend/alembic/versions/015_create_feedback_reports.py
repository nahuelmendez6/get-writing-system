"""Create feedback_reports table for teacher/admin bug reports and suggestions.

Revision ID: 015
Revises: 014
Create Date: 2026-12-17 13:40:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "015"
down_revision: str | None = "014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "feedback_reports",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "reporter_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reporter_name", sa.String(length=200), nullable=False),
        sa.Column("reporter_email", sa.String(length=255), nullable=True),
        sa.Column("reporter_role", sa.String(length=20), nullable=False),
        sa.Column("report_type", sa.String(length=20), nullable=False),
        sa.Column(
            "priority",
            sa.String(length=20),
            nullable=False,
            server_default="medium",
        ),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("page_url", sa.String(length=255), nullable=True),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default="open",
        ),
        sa.Column("admin_notes", sa.Text(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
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
            "report_type IN ('bug', 'suggestion')",
            name="ck_feedback_reports_type_valid",
        ),
        sa.CheckConstraint(
            "priority IN ('low', 'medium', 'high')",
            name="ck_feedback_reports_priority_valid",
        ),
        sa.CheckConstraint(
            "status IN ('open', 'in_review', 'resolved', 'dismissed')",
            name="ck_feedback_reports_status_valid",
        ),
    )
    op.create_index(
        "ix_feedback_reports_reporter_user_id",
        "feedback_reports",
        ["reporter_user_id"],
    )
    op.create_index(
        "ix_feedback_reports_reporter_role",
        "feedback_reports",
        ["reporter_role"],
    )
    op.create_index(
        "ix_feedback_reports_report_type",
        "feedback_reports",
        ["report_type"],
    )
    op.create_index(
        "ix_feedback_reports_status",
        "feedback_reports",
        ["status"],
    )
    op.create_index(
        "ix_feedback_reports_status_type",
        "feedback_reports",
        ["status", "report_type"],
    )


def downgrade() -> None:
    op.drop_index("ix_feedback_reports_status_type", table_name="feedback_reports")
    op.drop_index("ix_feedback_reports_status", table_name="feedback_reports")
    op.drop_index("ix_feedback_reports_report_type", table_name="feedback_reports")
    op.drop_index("ix_feedback_reports_reporter_role", table_name="feedback_reports")
    op.drop_index(
        "ix_feedback_reports_reporter_user_id", table_name="feedback_reports"
    )
    op.drop_table("feedback_reports")
