"""Idempotent async curriculum seed loader and CLI entrypoint.

Usage:
    python -m app.homework.seeds.loader --file app/homework/seeds/get3_curriculum.json
    python -m app.homework.seeds.loader --file <ruta.json> --dry-run
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.homework.models import CurriculumItem, CurriculumProfile, CurriculumUnit
from app.homework.seeds.schema import CurriculumSeedSchema

MAX_SEED_FILE_BYTES: int = 5 * 1024 * 1024  # 5 MiB defensive file size cap

ActionType = Literal["created", "updated", "unchanged"]


class SeedLoadReport(BaseModel):
    """Structured summary of an idempotent curriculum seed load operation."""

    profile_code: str
    profile_action: ActionType
    units_created: int = 0
    units_updated: int = 0
    units_unchanged: int = 0
    items_created: int = 0
    items_updated: int = 0
    items_unchanged: int = 0
    dry_run: bool = False


def _canonical_json(value: Any) -> str:
    """Serialize JSON-compatible values deterministically for semantic diffing."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def parse_seed_file(file_path: Path) -> CurriculumSeedSchema:
    """Read, size-check, JSON-decode, and strictly validate a curriculum seed file."""
    resolved = file_path.expanduser()
    if not resolved.exists():
        raise FileNotFoundError(f"Seed file not found: {resolved}")
    if not resolved.is_file():
        raise ValueError(f"Seed path is not a regular file: {resolved}")

    file_size = resolved.stat().st_size
    if file_size == 0:
        raise ValueError(f"Seed file is empty: {resolved}")
    if file_size > MAX_SEED_FILE_BYTES:
        raise ValueError(
            f"Seed file exceeds maximum allowed size of "
            f"{MAX_SEED_FILE_BYTES} bytes: {resolved} ({file_size} bytes)"
        )

    raw_text = resolved.read_text(encoding="utf-8")
    raw_data = json.loads(raw_text)
    return CurriculumSeedSchema.model_validate(raw_data)


async def _upsert_profile(
    db: AsyncSession,
    seed: CurriculumSeedSchema,
) -> tuple[CurriculumProfile, ActionType]:
    profile_seed = seed.profile
    desired_archetypes = [
        archetype.value for archetype in profile_seed.allowed_archetypes
    ]

    result = await db.execute(
        select(CurriculumProfile).where(CurriculumProfile.code == profile_seed.code)
    )
    existing = result.scalar_one_or_none()

    if existing is None:
        profile = CurriculumProfile(
            code=profile_seed.code,
            name=profile_seed.name,
            age_min=profile_seed.age_min,
            age_max=profile_seed.age_max,
            cefr_level=profile_seed.cefr_level,
            hint_language=profile_seed.hint_language,
            session_minutes_target=profile_seed.session_minutes_target,
            exercises_per_daily_pack=profile_seed.exercises_per_daily_pack,
            exercises_per_friday_quiz=profile_seed.exercises_per_friday_quiz,
            allowed_archetypes=desired_archetypes,
            band_defaults=profile_seed.band_defaults,
            tone_guidelines=profile_seed.tone_guidelines,
        )
        db.add(profile)
        await db.flush()
        return profile, "created"

    changed = (
        existing.name != profile_seed.name
        or existing.age_min != profile_seed.age_min
        or existing.age_max != profile_seed.age_max
        or existing.cefr_level != profile_seed.cefr_level
        or existing.hint_language != profile_seed.hint_language
        or existing.session_minutes_target != profile_seed.session_minutes_target
        or existing.exercises_per_daily_pack != profile_seed.exercises_per_daily_pack
        or existing.exercises_per_friday_quiz != profile_seed.exercises_per_friday_quiz
        or _canonical_json(existing.allowed_archetypes)
        != _canonical_json(desired_archetypes)
        or _canonical_json(existing.band_defaults)
        != _canonical_json(profile_seed.band_defaults)
        or existing.tone_guidelines != profile_seed.tone_guidelines
    )

    if not changed:
        return existing, "unchanged"

    existing.name = profile_seed.name
    existing.age_min = profile_seed.age_min
    existing.age_max = profile_seed.age_max
    existing.cefr_level = profile_seed.cefr_level
    existing.hint_language = profile_seed.hint_language
    existing.session_minutes_target = profile_seed.session_minutes_target
    existing.exercises_per_daily_pack = profile_seed.exercises_per_daily_pack
    existing.exercises_per_friday_quiz = profile_seed.exercises_per_friday_quiz
    existing.allowed_archetypes = desired_archetypes
    existing.band_defaults = profile_seed.band_defaults
    existing.tone_guidelines = profile_seed.tone_guidelines
    await db.flush()
    return existing, "updated"


async def load_curriculum_seed(
    db: AsyncSession,
    seed: CurriculumSeedSchema,
) -> SeedLoadReport:
    """Idempotently upsert a curriculum profile, its units, and its items by code.

    Guarantees:
    - Never deletes existing units or items (protects WeeklyClassLog RESTRICT FKs).
    - Preserves existing UUID primary keys on all updates.
    - Increments CurriculumItem.version strictly when semantic content changes.
    """
    profile, profile_action = await _upsert_profile(db, seed)

    report = SeedLoadReport(
        profile_code=profile.code,
        profile_action=profile_action,
    )

    for unit_seed in seed.units:
        unit_result = await db.execute(
            select(CurriculumUnit).where(CurriculumUnit.code == unit_seed.code)
        )
        existing_unit = unit_result.scalar_one_or_none()

        if existing_unit is None:
            unit = CurriculumUnit(
                profile_id=profile.id,
                code=unit_seed.code,
                title=unit_seed.title,
                unit_type=unit_seed.unit_type,
                term=unit_seed.term,
                season_tag=unit_seed.season_tag,
                sort_order=unit_seed.sort_order,
                paired_unit_code=unit_seed.paired_unit_code,
            )
            db.add(unit)
            await db.flush()
            report.units_created += 1
        else:
            unit = existing_unit
            unit_changed = (
                unit.profile_id != profile.id
                or unit.title != unit_seed.title
                or unit.unit_type != unit_seed.unit_type
                or unit.term != unit_seed.term
                or unit.season_tag != unit_seed.season_tag
                or unit.sort_order != unit_seed.sort_order
                or unit.paired_unit_code != unit_seed.paired_unit_code
            )
            if unit_changed:
                unit.profile_id = profile.id
                unit.title = unit_seed.title
                unit.unit_type = unit_seed.unit_type
                unit.term = unit_seed.term
                unit.season_tag = unit_seed.season_tag
                unit.sort_order = unit_seed.sort_order
                unit.paired_unit_code = unit_seed.paired_unit_code
                await db.flush()
                report.units_updated += 1
            else:
                report.units_unchanged += 1

        for item_seed in unit_seed.items:
            item_result = await db.execute(
                select(CurriculumItem).where(CurriculumItem.code == item_seed.code)
            )
            existing_item = item_result.scalar_one_or_none()

            if existing_item is None:
                item = CurriculumItem(
                    unit_id=unit.id,
                    code=item_seed.code,
                    title=item_seed.title,
                    item_type=item_seed.item_type,
                    target_content=item_seed.target_content,
                    common_traps=item_seed.common_traps,
                    scaffolding_rules=item_seed.scaffolding_rules,
                    few_shot_examples=item_seed.few_shot_examples,
                    recycles_item_codes=item_seed.recycles_item_codes,
                    sort_order=item_seed.sort_order,
                    version=1,
                )
                db.add(item)
                await db.flush()
                report.items_created += 1
            else:
                item_changed = (
                    existing_item.unit_id != unit.id
                    or existing_item.title != item_seed.title
                    or existing_item.item_type != item_seed.item_type
                    or _canonical_json(existing_item.target_content)
                    != _canonical_json(item_seed.target_content)
                    or _canonical_json(existing_item.common_traps)
                    != _canonical_json(item_seed.common_traps)
                    or _canonical_json(existing_item.scaffolding_rules)
                    != _canonical_json(item_seed.scaffolding_rules)
                    or _canonical_json(existing_item.few_shot_examples)
                    != _canonical_json(item_seed.few_shot_examples)
                    or _canonical_json(existing_item.recycles_item_codes)
                    != _canonical_json(item_seed.recycles_item_codes)
                    or existing_item.sort_order != item_seed.sort_order
                )
                if item_changed:
                    existing_item.unit_id = unit.id
                    existing_item.title = item_seed.title
                    existing_item.item_type = item_seed.item_type
                    existing_item.target_content = item_seed.target_content
                    existing_item.common_traps = item_seed.common_traps
                    existing_item.scaffolding_rules = item_seed.scaffolding_rules
                    existing_item.few_shot_examples = item_seed.few_shot_examples
                    existing_item.recycles_item_codes = item_seed.recycles_item_codes
                    existing_item.sort_order = item_seed.sort_order
                    existing_item.version += 1
                    await db.flush()
                    report.items_updated += 1
                else:
                    report.items_unchanged += 1

    return report


def build_arg_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser for the curriculum seed loader."""
    parser = argparse.ArgumentParser(
        prog="python -m app.homework.seeds.loader",
        description=(
            "Validate and idempotently load a multi-level curriculum JSON seed "
            "into PostgreSQL."
        ),
    )
    parser.add_argument(
        "--file",
        required=True,
        type=Path,
        help="Path to the curriculum JSON seed file.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate the JSON seed file without writing to the database.",
    )
    return parser


async def run_cli_async(
    file_path: Path,
    *,
    dry_run: bool = False,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
) -> tuple[int, str]:
    """Execute the seed loader CLI logic and return (exit_code, message)."""
    try:
        seed = parse_seed_file(file_path)
    except FileNotFoundError as exc:
        return 1, f"ERROR: {exc}"
    except json.JSONDecodeError as exc:
        return 1, f"ERROR: Invalid JSON in '{file_path}': {exc}"
    except ValidationError as exc:
        return 1, f"ERROR: Curriculum seed schema validation failed:\n{exc}"
    except ValueError as exc:
        return 1, f"ERROR: {exc}"

    total_units = len(seed.units)
    total_items = sum(len(unit.items) for unit in seed.units)

    if dry_run:
        return (
            0,
            f"DRY-RUN OK: Validated profile '{seed.profile.code}' "
            f"(schema v{seed.schema_version}, {total_units} units, "
            f"{total_items} items). No database changes were made.",
        )

    if session_factory is None:
        from app.core.database import AsyncSessionLocal

        session_factory = AsyncSessionLocal

    try:
        async with session_factory() as session:
            report = await load_curriculum_seed(session, seed)
            await session.commit()
    except Exception as exc:  # pragma: no cover - defensive CLI error handler
        return 1, f"ERROR: Database load failed: {exc}"

    return (
        0,
        f"SEED LOADED: profile='{report.profile_code}' ({report.profile_action}) | "
        f"units: +{report.units_created} ~{report.units_updated} "
        f"={report.units_unchanged} | "
        f"items: +{report.items_created} ~{report.items_updated} "
        f"={report.items_unchanged}",
    )


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for `python -m app.homework.seeds.loader`."""
    parser = build_arg_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    exit_code, message = asyncio.run(
        run_cli_async(args.file, dry_run=bool(args.dry_run))
    )
    stream = sys.stdout if exit_code == 0 else sys.stderr
    print(message, file=stream)
    return exit_code


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
