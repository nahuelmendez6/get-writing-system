"""Curriculum seed definitions and idempotent loaders for Homework Agent."""

from typing import TYPE_CHECKING, Any

from app.homework.seeds.schema import (
    AllowedArchetype,
    CurriculumItemSeedSchema,
    CurriculumProfileSeedSchema,
    CurriculumSeedSchema,
    CurriculumUnitSeedSchema,
)

if TYPE_CHECKING:
    from app.homework.seeds.loader import (
        SeedLoadReport,
        load_curriculum_seed,
        parse_seed_file,
    )

__all__ = [
    "AllowedArchetype",
    "CurriculumItemSeedSchema",
    "CurriculumProfileSeedSchema",
    "CurriculumSeedSchema",
    "CurriculumUnitSeedSchema",
    "SeedLoadReport",
    "load_curriculum_seed",
    "parse_seed_file",
]

_LOADER_EXPORTS = frozenset(
    {"SeedLoadReport", "load_curriculum_seed", "parse_seed_file"}
)


def __getattr__(name: str) -> Any:
    """Lazily expose loader symbols to keep `python -m` CLI runs warning-free."""
    if name in _LOADER_EXPORTS:
        from app.homework.seeds import loader

        return getattr(loader, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
