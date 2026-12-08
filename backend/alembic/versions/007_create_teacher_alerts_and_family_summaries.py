"""Create teacher_alerts, weekly_family_summaries, and course auto_send flag (HW-BE-06).

Revision ID: 007
Revises: 006
Create Date: 2026-12-08 16:05:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "007"
down_revision: str | None = "006"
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

    # 1. Add auto_send_family_summary flag to courses (defaults to False for pilot)
    op.add_column(
        "courses",
        sa.Column(
            "auto_send_family_summary",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )

    # 2. Create teacher_alerts table
    op.create_table(
        "teacher_alerts",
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
            nullable=False,
        ),
        sa.Column(
            "weekly_log_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("weekly_class_logs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "curriculum_item_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("curriculum_items.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("alert_type", sa.String(length=30), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "payload_json",
            jsonb,
            server_default=empty_obj_default,
            nullable=False,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "resolved_by",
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
            "alert_type IN ('inactive_student', 'high_error_student', "
            "'high_error_group')",
            name="ck_teacher_alerts_alert_type_valid",
        ),
        sa.CheckConstraint(
            "severity IN ('warning', 'high')",
            name="ck_teacher_alerts_severity_valid",
        ),
    )
    op.create_index("ix_teacher_alerts_course_id", "teacher_alerts", ["course_id"])
    op.create_index(
        "ix_teacher_alerts_weekly_log_id", "teacher_alerts", ["weekly_log_id"]
    )
    op.create_index("ix_teacher_alerts_student_id", "teacher_alerts", ["student_id"])
    op.create_index(
        "ix_teacher_alerts_curriculum_item_id",
        "teacher_alerts",
        ["curriculum_item_id"],
    )
    op.create_index("ix_teacher_alerts_alert_type", "teacher_alerts", ["alert_type"])
    op.create_index(
        "ix_teacher_alerts_course_log_resolved",
        "teacher_alerts",
        ["course_id", "weekly_log_id", "resolved_at"],
    )
    op.create_index(
        "ix_teacher_alerts_log_type",
        "teacher_alerts",
        ["weekly_log_id", "alert_type"],
    )

    # 3. Create weekly_family_summaries table
    op.create_table(
        "weekly_family_summaries",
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
            "weekly_log_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("weekly_class_logs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("summary_json", jsonb, nullable=False),
        sa.Column("share_token_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="draft",
            nullable=False,
        ),
        sa.Column("teacher_edited_json", jsonb, nullable=True),
        sa.Column("prompt_version", sa.String(length=50), nullable=True),
        sa.Column("model_used", sa.String(length=100), nullable=True),
        sa.Column("token_usage_json", jsonb, nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "open_count",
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
            "weekly_log_id",
            "student_id",
            name="uq_weekly_family_summaries_log_student",
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'approved', 'sent')",
            name="ck_weekly_family_summaries_status_valid",
        ),
        sa.CheckConstraint(
            "open_count >= 0",
            name="ck_weekly_family_summaries_open_count_non_negative",
        ),
    )
    op.create_index(
        "ix_weekly_family_summaries_student_id",
        "weekly_family_summaries",
        ["student_id"],
    )
    op.create_index(
        "ix_weekly_family_summaries_weekly_log_id",
        "weekly_family_summaries",
        ["weekly_log_id"],
    )
    op.create_index(
        "ix_weekly_family_summaries_share_token_hash",
        "weekly_family_summaries",
        ["share_token_hash"],
        unique=True,
    )
    op.create_index(
        "ix_weekly_family_summaries_status",
        "weekly_family_summaries",
        ["status"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_weekly_family_summaries_status", table_name="weekly_family_summaries"
    )
    op.drop_index(
        "ix_weekly_family_summaries_share_token_hash",
        table_name="weekly_family_summaries",
    )
    op.drop_index(
        "ix_weekly_family_summaries_weekly_log_id",
        table_name="weekly_family_summaries",
    )
    op.drop_index(
        "ix_weekly_family_summaries_student_id",
        table_name="weekly_family_summaries",
    )
    op.drop_table("weekly_family_summaries")

    op.drop_index("ix_teacher_alerts_log_type", table_name="teacher_alerts")
    op.drop_index(
        "ix_teacher_alerts_course_log_resolved", table_name="teacher_alerts"
    )
    op.drop_index("ix_teacher_alerts_alert_type", table_name="teacher_alerts")
    op.drop_index("ix_teacher_alerts_curriculum_item_id", table_name="teacher_alerts")
    op.drop_index("ix_teacher_alerts_student_id", table_name="teacher_alerts")
    op.drop_index("ix_teacher_alerts_weekly_log_id", table_name="teacher_alerts")
    op.drop_index("ix_teacher_alerts_course_id", table_name="teacher_alerts")
    op.drop_table("teacher_alerts")

    op.drop_column("courses", "auto_send_family_summary")
