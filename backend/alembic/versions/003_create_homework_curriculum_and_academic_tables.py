"""Create shared academic tables and homework curriculum/weekly-log tables.

Revision ID: 003
Revises: 002
Create Date: 2026-12-03 20:25:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "003"
down_revision: str | None = "002"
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
    empty_arr_default = _json_default("[]")

    # 1. Create users table
    op.create_table(
        "users",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("first_name", sa.String(length=100), nullable=False),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("birth_date", sa.Date(), nullable=True),
        sa.Column("guardian_consent_json", jsonb, nullable=True),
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
            "role IN ('admin', 'teacher', 'student')",
            name="ck_users_role_valid",
        ),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_role", "users", ["role"], unique=False)

    # 2. Create curriculum_profiles table
    op.create_table(
        "curriculum_profiles",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("age_min", sa.Integer(), nullable=False),
        sa.Column("age_max", sa.Integer(), nullable=False),
        sa.Column("cefr_level", sa.String(length=20), nullable=False),
        sa.Column(
            "session_minutes_target",
            sa.Integer(),
            server_default=sa.text("10"),
            nullable=False,
        ),
        sa.Column(
            "exercises_per_daily_pack",
            sa.Integer(),
            server_default=sa.text("7"),
            nullable=False,
        ),
        sa.Column(
            "exercises_per_friday_quiz",
            sa.Integer(),
            server_default=sa.text("10"),
            nullable=False,
        ),
        sa.Column(
            "allowed_archetypes",
            jsonb,
            server_default=empty_arr_default,
            nullable=False,
        ),
        sa.Column(
            "band_defaults",
            jsonb,
            server_default=empty_obj_default,
            nullable=False,
        ),
        sa.Column(
            "tone_guidelines",
            sa.Text(),
            server_default=sa.text("''"),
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
        sa.CheckConstraint(
            "age_min >= 3 AND age_max >= age_min",
            name="ck_curriculum_profiles_age_range",
        ),
        sa.CheckConstraint(
            "session_minutes_target > 0",
            name="ck_curriculum_profiles_session_minutes",
        ),
        sa.CheckConstraint(
            "exercises_per_daily_pack > 0 AND exercises_per_friday_quiz > 0",
            name="ck_curriculum_profiles_exercise_counts",
        ),
    )
    op.create_index(
        "ix_curriculum_profiles_code", "curriculum_profiles", ["code"], unique=True
    )
    op.create_index(
        "ix_curriculum_profiles_cefr_level",
        "curriculum_profiles",
        ["cefr_level"],
        unique=False,
    )

    # 3. Create curriculum_units table
    op.create_table(
        "curriculum_units",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("curriculum_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("unit_type", sa.String(length=20), nullable=False),
        sa.Column("term", sa.Integer(), nullable=False),
        sa.Column(
            "sort_order",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("paired_unit_code", sa.String(length=50), nullable=True),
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
            "unit_type IN ('book', 'bridging', 'phonics')",
            name="ck_curriculum_units_unit_type_valid",
        ),
        sa.CheckConstraint(
            "term >= 1 AND term <= 3",
            name="ck_curriculum_units_term_range",
        ),
    )
    op.create_index(
        "ix_curriculum_units_profile_id",
        "curriculum_units",
        ["profile_id"],
        unique=False,
    )
    op.create_index(
        "ix_curriculum_units_code", "curriculum_units", ["code"], unique=True
    )
    op.create_index(
        "ix_curriculum_units_unit_type",
        "curriculum_units",
        ["unit_type"],
        unique=False,
    )
    op.create_index(
        "ix_curriculum_units_profile_term_order",
        "curriculum_units",
        ["profile_id", "term", "sort_order"],
        unique=False,
    )

    # 4. Create curriculum_items table
    op.create_table(
        "curriculum_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "unit_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("curriculum_units.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("item_type", sa.String(length=30), nullable=False),
        sa.Column(
            "target_content",
            jsonb,
            server_default=empty_obj_default,
            nullable=False,
        ),
        sa.Column(
            "common_traps",
            jsonb,
            server_default=empty_arr_default,
            nullable=False,
        ),
        sa.Column(
            "scaffolding_rules",
            jsonb,
            server_default=empty_obj_default,
            nullable=False,
        ),
        sa.Column(
            "few_shot_examples",
            jsonb,
            server_default=empty_arr_default,
            nullable=False,
        ),
        sa.Column(
            "recycles_item_codes",
            jsonb,
            server_default=empty_arr_default,
            nullable=False,
        ),
        sa.Column(
            "sort_order",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "version",
            sa.Integer(),
            server_default=sa.text("1"),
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
        sa.CheckConstraint(
            "item_type IN ('vocabulary', 'grammar', 'phonics', 'bridging', "
            "'reading_writing', 'listening')",
            name="ck_curriculum_items_item_type_valid",
        ),
        sa.CheckConstraint(
            "version >= 1",
            name="ck_curriculum_items_version_positive",
        ),
    )
    op.create_index(
        "ix_curriculum_items_unit_id", "curriculum_items", ["unit_id"], unique=False
    )
    op.create_index(
        "ix_curriculum_items_code", "curriculum_items", ["code"], unique=True
    )
    op.create_index(
        "ix_curriculum_items_item_type",
        "curriculum_items",
        ["item_type"],
        unique=False,
    )
    op.create_index(
        "ix_curriculum_items_unit_order",
        "curriculum_items",
        ["unit_id", "sort_order"],
        unique=False,
    )

    # 5. Create courses table (with optional curriculum_profile_id FK)
    op.create_table(
        "courses",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("level", sa.String(length=20), nullable=False),
        sa.Column(
            "academic_period",
            sa.String(length=50),
            server_default=sa.text("'2026-2027'"),
            nullable=False,
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "curriculum_profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("curriculum_profiles.id", ondelete="SET NULL"),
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
    )
    op.create_index("ix_courses_code", "courses", ["code"], unique=True)
    op.create_index("ix_courses_level", "courses", ["level"], unique=False)
    op.create_index(
        "ix_courses_curriculum_profile_id",
        "courses",
        ["curriculum_profile_id"],
        unique=False,
    )

    # 6. Create course_teachers table
    op.create_table(
        "course_teachers",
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
            "teacher_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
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
            "course_id",
            "teacher_id",
            name="uq_course_teachers_course_teacher",
        ),
    )
    op.create_index(
        "ix_course_teachers_course_id", "course_teachers", ["course_id"], unique=False
    )
    op.create_index(
        "ix_course_teachers_teacher_id", "course_teachers", ["teacher_id"], unique=False
    )

    # 7. Create course_enrollments table (with private learning_band default 'core')
    op.create_table(
        "course_enrollments",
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
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.Column(
            "learning_band",
            sa.String(length=20),
            server_default=sa.text("'core'"),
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
        sa.CheckConstraint(
            "status IN ('active', 'inactive', 'completed')",
            name="ck_course_enrollments_status_valid",
        ),
        sa.CheckConstraint(
            "learning_band IN ('support', 'core', 'plus')",
            name="ck_course_enrollments_learning_band_valid",
        ),
        sa.UniqueConstraint(
            "course_id",
            "student_id",
            name="uq_course_enrollments_course_student",
        ),
    )
    op.create_index(
        "ix_course_enrollments_course_id",
        "course_enrollments",
        ["course_id"],
        unique=False,
    )
    op.create_index(
        "ix_course_enrollments_student_id",
        "course_enrollments",
        ["student_id"],
        unique=False,
    )
    op.create_index(
        "ix_course_enrollments_status",
        "course_enrollments",
        ["status"],
        unique=False,
    )
    op.create_index(
        "ix_course_enrollments_course_status",
        "course_enrollments",
        ["course_id", "status"],
        unique=False,
    )

    # 8. Create weekly_class_logs table
    op.create_table(
        "weekly_class_logs",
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
            "teacher_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("week_start_date", sa.Date(), nullable=False),
        sa.Column("teacher_notes", sa.Text(), nullable=True),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'draft'"),
            nullable=False,
        ),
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
            "status IN ('draft', 'published')",
            name="ck_weekly_class_logs_status_valid",
        ),
        sa.UniqueConstraint(
            "course_id",
            "week_start_date",
            name="uq_weekly_class_logs_course_week",
        ),
    )
    op.create_index(
        "ix_weekly_class_logs_course_id",
        "weekly_class_logs",
        ["course_id"],
        unique=False,
    )
    op.create_index(
        "ix_weekly_class_logs_teacher_id",
        "weekly_class_logs",
        ["teacher_id"],
        unique=False,
    )
    op.create_index(
        "ix_weekly_class_logs_week_start_date",
        "weekly_class_logs",
        ["week_start_date"],
        unique=False,
    )
    op.create_index(
        "ix_weekly_class_logs_status",
        "weekly_class_logs",
        ["status"],
        unique=False,
    )
    op.create_index(
        "ix_weekly_class_logs_course_status",
        "weekly_class_logs",
        ["course_id", "status"],
        unique=False,
    )

    # 9. Create weekly_log_items bridge table
    op.create_table(
        "weekly_log_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "weekly_log_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("weekly_class_logs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "curriculum_item_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("curriculum_items.id", ondelete="RESTRICT"),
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
            "curriculum_item_id",
            name="uq_weekly_log_items_log_item",
        ),
    )
    op.create_index(
        "ix_weekly_log_items_weekly_log_id",
        "weekly_log_items",
        ["weekly_log_id"],
        unique=False,
    )
    op.create_index(
        "ix_weekly_log_items_curriculum_item_id",
        "weekly_log_items",
        ["curriculum_item_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_weekly_log_items_curriculum_item_id", table_name="weekly_log_items"
    )
    op.drop_index("ix_weekly_log_items_weekly_log_id", table_name="weekly_log_items")
    op.drop_table("weekly_log_items")

    op.drop_index("ix_weekly_class_logs_course_status", table_name="weekly_class_logs")
    op.drop_index("ix_weekly_class_logs_status", table_name="weekly_class_logs")
    op.drop_index(
        "ix_weekly_class_logs_week_start_date", table_name="weekly_class_logs"
    )
    op.drop_index("ix_weekly_class_logs_teacher_id", table_name="weekly_class_logs")
    op.drop_index("ix_weekly_class_logs_course_id", table_name="weekly_class_logs")
    op.drop_table("weekly_class_logs")

    op.drop_index(
        "ix_course_enrollments_course_status", table_name="course_enrollments"
    )
    op.drop_index("ix_course_enrollments_status", table_name="course_enrollments")
    op.drop_index("ix_course_enrollments_student_id", table_name="course_enrollments")
    op.drop_index("ix_course_enrollments_course_id", table_name="course_enrollments")
    op.drop_table("course_enrollments")

    op.drop_index("ix_course_teachers_teacher_id", table_name="course_teachers")
    op.drop_index("ix_course_teachers_course_id", table_name="course_teachers")
    op.drop_table("course_teachers")

    op.drop_index("ix_courses_curriculum_profile_id", table_name="courses")
    op.drop_index("ix_courses_level", table_name="courses")
    op.drop_index("ix_courses_code", table_name="courses")
    op.drop_table("courses")

    op.drop_index("ix_curriculum_items_unit_order", table_name="curriculum_items")
    op.drop_index("ix_curriculum_items_item_type", table_name="curriculum_items")
    op.drop_index("ix_curriculum_items_code", table_name="curriculum_items")
    op.drop_index("ix_curriculum_items_unit_id", table_name="curriculum_items")
    op.drop_table("curriculum_items")

    op.drop_index(
        "ix_curriculum_units_profile_term_order", table_name="curriculum_units"
    )
    op.drop_index("ix_curriculum_units_unit_type", table_name="curriculum_units")
    op.drop_index("ix_curriculum_units_code", table_name="curriculum_units")
    op.drop_index("ix_curriculum_units_profile_id", table_name="curriculum_units")
    op.drop_table("curriculum_units")

    op.drop_index(
        "ix_curriculum_profiles_cefr_level", table_name="curriculum_profiles"
    )
    op.drop_index("ix_curriculum_profiles_code", table_name="curriculum_profiles")
    op.drop_table("curriculum_profiles")

    op.drop_index("ix_users_role", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
