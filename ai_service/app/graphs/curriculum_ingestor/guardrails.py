"""Deterministic contract validation (Node 3) and pedagogical audit (Node 4) for HW-AI-04."""

from __future__ import annotations

import json
from typing import Any

from pydantic import ValidationError

from app.core.sanitizer import PIISanitizer
from app.graphs.curriculum_ingestor.seasonal_taxonomy import (
    normalize_seed_dict_seasonal_units,
)
from app.graphs.homework_generator.guardrails import AMERICANISM_PATTERNS
from app.schemas.curriculum_ingest import (
    CurriculumIngestRequest,
    CurriculumSeedSchema,
)

MAX_RECOMMENDED_ITEMS_PER_UNIT = 10


def validate_curriculum_contract(
    draft_seed: dict[str, Any] | None,
    request: CurriculumIngestRequest,
) -> tuple[CurriculumSeedSchema | None, list[str]]:
    """Node 3: Pure-Python validation against CurriculumSeedSchema v1.0 & update invariants."""
    if not draft_seed or not isinstance(draft_seed, dict):
        return None, ["Generated draft_seed is empty or not a JSON object."]

    # Ensure profile metadata matches requested profile code strictly
    normalized = dict(draft_seed)
    normalized.setdefault("schema_version", "1.0")
    if not isinstance(normalized.get("profile"), dict):
        normalized["profile"] = request.profile.model_dump(mode="json")
    else:
        # Force profile code and preserve hint_language from request
        prof = dict(normalized["profile"])
        prof["code"] = request.profile.code
        prof.setdefault("hint_language", request.profile.hint_language)
        normalized["profile"] = prof

    # Deterministically classify & normalize all festivity/vacation units and items
    # so every festivity lands in its dedicated nested tab with exact season_tag & term.
    normalized = normalize_seed_dict_seasonal_units(normalized)

    try:
        seed = CurriculumSeedSchema.model_validate(normalized)
    except ValidationError as exc:
        errors = [
            f"Schema validation error at {'.'.join(str(loc) for loc in err['loc'])}: {err['msg']}"
            for err in exc.errors()
        ]
        return None, errors

    errors = []

    # Verify update mode preserves existing unit & item codes
    if request.existing_curriculum_json and isinstance(
        request.existing_curriculum_json.get("units"), list
    ):
        existing_unit_codes: set[str] = set()
        existing_item_codes: set[str] = set()
        for raw_unit in request.existing_curriculum_json["units"]:
            if isinstance(raw_unit, dict) and isinstance(raw_unit.get("code"), str):
                existing_unit_codes.add(raw_unit["code"])
                for raw_item in raw_unit.get("items", []):
                    if isinstance(raw_item, dict) and isinstance(
                        raw_item.get("code"), str
                    ):
                        existing_item_codes.add(raw_item["code"])

        generated_unit_codes = {u.code for u in seed.units}
        generated_item_codes = {i.code for u in seed.units for i in u.items}

        missing_units = sorted(existing_unit_codes - generated_unit_codes)
        missing_items = sorted(existing_item_codes - generated_item_codes)
        if missing_units:
            errors.append(
                f"Update mode must preserve existing unit codes; missing: {missing_units}"
            )
        if missing_items:
            errors.append(
                f"Update mode must preserve existing item codes; missing: {missing_items[:10]}"
            )

    return seed, errors


def audit_curriculum_pedagogy(
    seed: CurriculumSeedSchema,
    extraction_warnings: list[str],
) -> list[str]:
    """Node 4: Non-blocking pedagogical audit producing coordinator review warnings.

    Checks:
    - British English vs Americanisms across unit titles, item titles, target_content,
      and few_shot_examples.
    - Hard PII / student name leakage in generated seed JSON.
    - Presence of at least 1 few_shot_example per curriculum item.
    - Presence of all 3 scaffolding bands (support, core, plus) per item.
    - Oversized units (>10 items) suggesting split for cleaner weekly checklists.
    - Propagates extraction warnings (e.g. suspected scanned PDF pages).
    """
    warnings: list[str] = list(extraction_warnings)

    americanism_hits: set[str] = set()
    pii_hits: set[str] = set()
    missing_examples: list[str] = []
    incomplete_scaffolding: list[str] = []

    for unit in seed.units:
        if len(unit.items) > MAX_RECOMMENDED_ITEMS_PER_UNIT:
            warnings.append(
                f"Unit '{unit.code}' ({unit.title}) has {len(unit.items)} items; "
                "consider splitting it to make the weekly teacher checklist easier to manage."
            )

        for item in unit.items:
            if not item.few_shot_examples:
                missing_examples.append(item.code)

            missing_bands = {"support", "core", "plus"} - set(
                item.scaffolding_rules.keys()
            )
            if missing_bands:
                incomplete_scaffolding.append(
                    f"{item.code} (missing: {', '.join(sorted(missing_bands))})"
                )

            item_blob = json.dumps(
                {
                    "title": item.title,
                    "target_content": item.target_content,
                    "common_traps": item.common_traps,
                    "few_shot_examples": item.few_shot_examples,
                },
                ensure_ascii=False,
            )

            for us_term, us_pattern, uk_term in AMERICANISM_PATTERNS:
                if us_pattern.search(item_blob):
                    americanism_hits.add(f"'{us_term}' -> '{uk_term}' (in {item.code})")

            sanitized = PIISanitizer.sanitize(item_blob, force=True)
            for red in sanitized.redactions:
                if red.category in {
                    "EMAIL",
                    "PHONE",
                    "ID",
                    "ADDRESS",
                    "STUDENT_NAME",
                }:
                    pii_hits.add(f"{red.category} in {item.code}")

    if americanism_hits:
        sample = "; ".join(sorted(americanism_hits)[:8])
        warnings.append(
            f"Possible Americanisms detected (please check British English): {sample}."
        )

    if pii_hits:
        sample = ", ".join(sorted(pii_hits)[:8])
        warnings.append(
            f"Possible PII / personal name detected in the draft ({sample}); "
            "please review it before publishing."
        )

    if missing_examples:
        sample = ", ".join(missing_examples[:10])
        warnings.append(
            f"{len(missing_examples)} item(s) are missing 'few_shot_examples': {sample}."
        )

    if incomplete_scaffolding:
        sample = "; ".join(incomplete_scaffolding[:6])
        warnings.append(
            f"{len(incomplete_scaffolding)} item(s) do not have all 3 bands "
            f"(support/core/plus): {sample}."
        )

    return warnings
