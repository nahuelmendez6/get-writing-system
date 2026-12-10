"""Add parent role, parent_student_links, student_access_code, school_grade, pre_enrolled.

Revision ID: 009
Revises: 008
Create Date: 2026-12-10 18:45:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "009"
down_revision: str | None = "008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_constraint("ck_users_role_valid", type_="check")
        batch_op.alter_column(
            "email",
            existing_type=sa.String(length=255),
            nullable=True,
        )
        batch_op.add_column(
            sa.Column("school_grade", sa.String(length=60), nullable=True)
        )
        batch_op.add_column(
            sa.Column("student_access_code", sa.String(length=40), nullable=True)
        )
        batch_op.create_check_constraint(
            "ck_users_role_valid",
            "role IN ('admin', 'teacher', 'student', 'parent')",
        )
        batch_op.create_index(
            "ix_users_student_access_code",
            ["student_access_code"],
            unique=True,
        )

    op.create_table(
        "parent_student_links",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "parent_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("relationship_label", sa.String(length=40), nullable=True),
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
            "parent_id",
            "student_id",
            name="uq_parent_student_links_pair",
        ),
    )
    op.create_index(
        "ix_parent_student_links_parent_id",
        "parent_student_links",
        ["parent_id"],
    )
    op.create_index(
        "ix_parent_student_links_student_id",
        "parent_student_links",
        ["student_id"],
    )

    with op.batch_alter_table("course_enrollments") as batch_op:
        batch_op.drop_constraint(
            "ck_course_enrollments_status_valid", type_="check"
        )
        batch_op.add_column(
            sa.Column(
                "summer_profile_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey(
                    "curriculum_profiles.id",
                    name="fk_course_enrollments_summer_profile_id",
                    ondelete="SET NULL",
                ),
                nullable=True,
            )
        )
        batch_op.create_check_constraint(
            "ck_course_enrollments_status_valid",
            "status IN ('active', 'pre_enrolled', 'inactive', 'completed')",
        )
        batch_op.create_index(
            "ix_course_enrollments_summer_profile_id",
            ["summer_profile_id"],
        )


def downgrade() -> None:
    with op.batch_alter_table("course_enrollments") as batch_op:
        batch_op.drop_index("ix_course_enrollments_summer_profile_id")
        batch_op.drop_constraint(
            "ck_course_enrollments_status_valid", type_="check"
        )
        batch_op.drop_column("summer_profile_id")
        batch_op.create_check_constraint(
            "ck_course_enrollments_status_valid",
            "status IN ('active', 'inactive', 'completed')",
        )

    op.drop_index(
        "ix_parent_student_links_student_id", table_name="parent_student_links"
    )
    op.drop_index(
        "ix_parent_student_links_parent_id", table_name="parent_student_links"
    )
    op.drop_table("parent_student_links")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_index("ix_users_student_access_code")
        batch_op.drop_constraint("ck_users_role_valid", type_="check")
        batch_op.drop_column("student_access_code")
        batch_op.drop_column("school_grade")
        batch_op.alter_column(
            "email",
            existing_type=sa.String(length=255),
            nullable=False,
        )
        batch_op.create_check_constraint(
            "ck_users_role_valid",
            "role IN ('admin', 'teacher', 'student')",
        )
