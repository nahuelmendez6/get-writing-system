"""Idempotent CLI seed preparing real accounts, GET 3 curriculum & pilot course.

Usage:
    python -m app.core.seed_demo
"""

from __future__ import annotations

import asyncio
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.security import hash_password
from app.core.student_code import build_parent_initial_password
from app.homework.models import CurriculumProfile
from app.homework.seeds.loader import load_curriculum_seed, parse_seed_file
from app.models.academic import (
    Course,
    CourseEnrollment,
    CourseTeacher,
    EnrollmentStatus,
    LearningBand,
    ParentStudentLink,
    User,
    UserRole,
)

DEFAULT_GET3_SEED_PATH = (
    Path(__file__).resolve().parent.parent
    / "homework"
    / "seeds"
    / "get3_curriculum.json"
)


@dataclass(frozen=True)
class SeedAccountSpec:
    """Declarative institutional account seeded for the live demo."""

    email: str
    first_name: str
    full_name: str
    initial_dni: str
    role: UserRole
    birth_date: date | None = None
    school_grade: str | None = None
    student_access_code: str | None = None
    learning_band: LearningBand | None = None


DEMO_ACCOUNTS: tuple[SeedAccountSpec, ...] = (
    SeedAccountSpec(
        email="superadmin@getidiomas.com",
        first_name="SuperAdmin",
        full_name="System Super Administrator",
        initial_dni="00000001",
        role=UserRole.SUPERADMIN,
    ),
    SeedAccountSpec(
        email="admin@getidiomas.com",
        first_name="Management",
        full_name="Get Idiomas Management",
        initial_dni="10000001",
        role=UserRole.ADMIN,
    ),
    SeedAccountSpec(
        email="laura@getidiomas.com",
        first_name="Laura",
        full_name="Laura Gómez",
        initial_dni="20000002",
        role=UserRole.TEACHER,
    ),
    SeedAccountSpec(
        email="lucas@getidiomas.com",
        first_name="Lucas",
        full_name="Lucas Martín",
        initial_dni="30000001",
        role=UserRole.STUDENT,
        birth_date=date(2017, 4, 12),
        school_grade="Year 3 Primary",
        student_access_code="GET3-LUCAS-01",
        learning_band=LearningBand.CORE,
    ),
    SeedAccountSpec(
        email="mia@getidiomas.com",
        first_name="Mia",
        full_name="Mia Romero",
        initial_dni="30000002",
        role=UserRole.STUDENT,
        birth_date=date(2017, 9, 3),
        school_grade="Year 3 Primary",
        student_access_code="GET3-MIA-01",
        learning_band=LearningBand.SUPPORT,
    ),
    SeedAccountSpec(
        email="hugo@getidiomas.com",
        first_name="Hugo",
        full_name="Hugo Sánchez",
        initial_dni="30000003",
        role=UserRole.STUDENT,
        birth_date=date(2016, 11, 20),
        school_grade="Year 4 Primary",
        student_access_code="GET3-HUGO-01",
        learning_band=LearningBand.PLUS,
    ),
    SeedAccountSpec(
        email="maria.martin@familia.getidiomas.com",
        first_name="María",
        full_name="María Martín",
        initial_dni=build_parent_initial_password("Lucas Martín", "Lucas"),
        role=UserRole.PARENT,
    ),
)

DEMO_COURSE_CODE = "GET3-MON-1740"
DEMO_COURSE_NAME = "GET 3 Monday 17:40"
DEMO_COURSE_LEVEL = "A1"
DEMO_ACADEMIC_PERIOD = "2026-2027"


@dataclass
class DemoSeedReport:
    """Summary returned after idempotent demo seeding."""

    profile_code: str
    users_created: int = 0
    users_existing: int = 0
    course_created: bool = False
    teacher_assigned: bool = False
    enrollments_created: int = 0


async def _upsert_user(db: AsyncSession, spec: SeedAccountSpec) -> tuple[User, bool]:
    stmt = select(User).where(
        User.email.is_not(None),
        func.lower(User.email) == spec.email.lower(),
    )
    existing = (await db.execute(stmt)).scalar_one_or_none()
    if existing is not None:
        if spec.school_grade and not existing.school_grade:
            existing.school_grade = spec.school_grade
        if spec.student_access_code and not existing.student_access_code:
            existing.student_access_code = spec.student_access_code
        return existing, False

    user = User(
        email=spec.email.lower(),
        first_name=spec.first_name,
        full_name=spec.full_name,
        password_hash=hash_password(spec.initial_dni),
        role=spec.role,
        is_active=True,
        birth_date=spec.birth_date,
        school_grade=spec.school_grade,
        student_access_code=spec.student_access_code,
    )
    db.add(user)
    await db.flush()
    return user, True


async def seed_demo_data(
    db: AsyncSession,
    *,
    curriculum_seed_path: Path = DEFAULT_GET3_SEED_PATH,
) -> DemoSeedReport:
    """Idempotently load GET 3 curriculum, real accounts, pilot course & enrollments."""
    seed = parse_seed_file(curriculum_seed_path)
    curriculum_report = await load_curriculum_seed(db, seed)

    profile = (
        await db.execute(
            select(CurriculumProfile).where(
                CurriculumProfile.code == curriculum_report.profile_code
            )
        )
    ).scalar_one()

    report = DemoSeedReport(profile_code=profile.code)
    users_by_email: dict[str, User] = {}

    for spec in DEMO_ACCOUNTS:
        user, created = await _upsert_user(db, spec)
        users_by_email[spec.email] = user
        if created:
            report.users_created += 1
        else:
            report.users_existing += 1

    course = (
        await db.execute(select(Course).where(Course.code == DEMO_COURSE_CODE))
    ).scalar_one_or_none()
    if course is None:
        course = Course(
            code=DEMO_COURSE_CODE,
            name=DEMO_COURSE_NAME,
            level=DEMO_COURSE_LEVEL,
            academic_period=DEMO_ACADEMIC_PERIOD,
            is_active=True,
            curriculum_profile_id=profile.id,
        )
        db.add(course)
        await db.flush()
        report.course_created = True
    elif course.curriculum_profile_id != profile.id:
        course.curriculum_profile_id = profile.id
        await db.flush()

    teacher = users_by_email["laura@getidiomas.com"]
    existing_teacher_link = (
        await db.execute(
            select(CourseTeacher).where(
                CourseTeacher.course_id == course.id,
                CourseTeacher.teacher_id == teacher.id,
            )
        )
    ).scalar_one_or_none()
    if existing_teacher_link is None:
        db.add(CourseTeacher(course_id=course.id, teacher_id=teacher.id))
        await db.flush()
        report.teacher_assigned = True

    for spec in DEMO_ACCOUNTS:
        if spec.role != UserRole.STUDENT:
            continue
        student = users_by_email[spec.email]
        existing_enr = (
            await db.execute(
                select(CourseEnrollment).where(
                    CourseEnrollment.course_id == course.id,
                    CourseEnrollment.student_id == student.id,
                )
            )
        ).scalar_one_or_none()
        if existing_enr is None:
            db.add(
                CourseEnrollment(
                    course_id=course.id,
                    student_id=student.id,
                    status=EnrollmentStatus.ACTIVE,
                    learning_band=spec.learning_band or LearningBand.CORE,
                )
            )
            await db.flush()
            report.enrollments_created += 1

    # Link demo parent María Martín to Lucas Martín
    parent_user = users_by_email.get("maria.martin@familia.getidiomas.com")
    lucas_user = users_by_email.get("lucas@getidiomas.com")
    if parent_user is not None and lucas_user is not None:
        existing_link = (
            await db.execute(
                select(ParentStudentLink).where(
                    ParentStudentLink.parent_id == parent_user.id,
                    ParentStudentLink.student_id == lucas_user.id,
                )
            )
        ).scalar_one_or_none()
        if existing_link is None:
            db.add(
                ParentStudentLink(
                    parent_id=parent_user.id,
                    student_id=lucas_user.id,
                    relationship_label="Mother",
                )
            )
            await db.flush()

    return report


async def run_seed_demo_async(
    session_factory: async_sessionmaker[AsyncSession] | None = None,
) -> DemoSeedReport:
    """Open an async DB session, run idempotent demo seed, and commit."""
    if session_factory is None:
        from app.core.config import settings
        from app.core.database import AsyncSessionLocal, engine
        from app.core.models import Base

        # Ensure all ORM models are registered before optional SQLite schema init
        if settings.async_database_url.startswith("sqlite"):
            from app.homework import models as _hw_models  # noqa: F401
            from app.models import academic as _ac_models  # noqa: F401
            from app.models import audit as _audit_models  # noqa: F401
            from app.models import consumption as _cons_models  # noqa: F401
            from app.models import rubric as _rub_models  # noqa: F401

            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

        session_factory = AsyncSessionLocal

    async with session_factory() as session:
        report = await seed_demo_data(session)
        await session.commit()
        return report


def main() -> int:
    """CLI entrypoint for `python -m app.core.seed_demo`."""
    try:
        report = asyncio.run(run_seed_demo_async())
    except Exception as exc:  # pragma: no cover
        print(f"ERROR: Demo seed failed: {exc}", file=sys.stderr)
        return 1

    print(
        f"DEMO SEED OK | profile={report.profile_code} | "
        f"users: +{report.users_created} existing={report.users_existing} | "
        f"course_created={report.course_created} | "
        f"teacher_assigned={report.teacher_assigned} | "
        f"enrollments_created={report.enrollments_created}"
    )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
