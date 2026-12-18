"""Unified festivity & vacation taxonomy and deterministic seed normalizer.

Ensures every festivity or vacation activity across uploaded curriculum files,
JSON imports, manual edits, and seeds maps consistently to:
- ``unit_type = 'festivity'`` (Terms 1-3) or ``'summer_review'`` (Term 4)
- a specific normalized lowercase ``season_tag`` slug (standard catalog OR dynamic)
- the matching academic term (1, 2, 3, or 4 exclusively for Summer)
- zero regular academic units (book/bridging/phonics) leaking into Term 4.
"""

from __future__ import annotations

import copy
import re
import unicodedata
from dataclasses import dataclass
from typing import Any

SEASON_TAG_REGEX = r"^[a-z][a-z0-9_-]{1,39}$"
_SEASON_TAG_COMPILED = re.compile(SEASON_TAG_REGEX)


@dataclass(frozen=True, slots=True)
class FestivitySpec:
    """Canonical metadata for a standard festivity or vacation period."""

    slug: str
    label: str
    default_term: int
    is_summer: bool
    patterns: tuple[re.Pattern[str], ...]


def _compile_patterns(*raw_patterns: str) -> tuple[re.Pattern[str], ...]:
    return tuple(re.compile(pat, re.IGNORECASE) for pat in raw_patterns)


SEASONAL_CATALOG: tuple[FestivitySpec, ...] = (
    # Term 1 (Sept - Dec)
    FestivitySpec(
        slug="halloween",
        label="Halloween",
        default_term=1,
        is_summer=False,
        patterns=_compile_patterns(
            r"\bhalloween\b",
            r"\ball\s+hallows\b",
            r"\btrick\s+or\s+treat\b",
        ),
    ),
    FestivitySpec(
        slug="bonfire_night",
        label="Bonfire Night",
        default_term=1,
        is_summer=False,
        patterns=_compile_patterns(
            r"\bbonfire\s+night\b",
            r"\bguy\s+fawkes\b",
            r"\bfireworks\s+night\b",
        ),
    ),
    FestivitySpec(
        slug="thanksgiving",
        label="Thanksgiving",
        default_term=1,
        is_summer=False,
        patterns=_compile_patterns(
            r"\bthanksgiving\b",
            r"\bacci[oó]n\s+de\s+gracias\b",
        ),
    ),
    FestivitySpec(
        slug="christmas",
        label="Christmas",
        default_term=1,
        is_summer=False,
        patterns=_compile_patterns(
            r"\bchristmas\b",
            r"\bxmas\b",
            r"\bnavidad(?:es|eñ[ao]s?)?\b",
            r"\bwinter\s+(?:holidays?|vacation|break)\b",
            r"\bvacaciones\s+de\s+(?:invierno|navidad)\b",
            r"\bfather\s+christmas\b",
            r"\bthree\s+kings\b",
            r"\breyes\s+magos\b",
        ),
    ),
    # Term 2 (Jan - Apr)
    FestivitySpec(
        slug="new_year",
        label="New Year",
        default_term=2,
        is_summer=False,
        patterns=_compile_patterns(
            r"\bnew\s+year(?:'s)?\b",
            r"\ba[nñ]o\s+nuevo\b",
        ),
    ),
    FestivitySpec(
        slug="chinese_new_year",
        label="Chinese New Year",
        default_term=2,
        is_summer=False,
        patterns=_compile_patterns(
            r"\bchinese\s+new\s+year\b",
            r"\blunar\s+new\s+year\b",
            r"\ba[nñ]o\s+nuevo\s+chino\b",
        ),
    ),
    FestivitySpec(
        slug="valentines",
        label="Valentine's Day",
        default_term=2,
        is_summer=False,
        patterns=_compile_patterns(
            r"\bvalentine(?:'?s)?(?:\s+day)?\b",
            r"\bsan\s+valent[ií]n\b",
        ),
    ),
    FestivitySpec(
        slug="carnival",
        label="Carnival",
        default_term=2,
        is_summer=False,
        patterns=_compile_patterns(
            r"\bcarnival\b",
            r"\bcarnaval(?:es)?\b",
            r"\bpancake\s+day\b",
            r"\bshrove\s+tuesday\b",
            r"\bmardi\s+gras\b",
        ),
    ),
    FestivitySpec(
        slug="st_patricks",
        label="St. Patrick's Day",
        default_term=2,
        is_summer=False,
        patterns=_compile_patterns(
            r"\bst\.?\s*patrick(?:'?s)?\b",
            r"\bsaint\s+patrick(?:'?s)?\b",
            r"\bsan\s+patricio\b",
        ),
    ),
    FestivitySpec(
        slug="easter",
        label="Easter",
        default_term=2,
        is_summer=False,
        patterns=_compile_patterns(
            r"\beaster\b",
            r"\bpascua\b",
            r"\bsemana\s+santa\b",
            r"\bspring\s+(?:holidays?|vacation|break)\b",
            r"\bvacaciones\s+de\s+(?:primavera|semana\s+santa|pascua)\b",
        ),
    ),
    # Term 3 (Apr - Jun)
    FestivitySpec(
        slug="april_fools",
        label="April Fools' Day",
        default_term=3,
        is_summer=False,
        patterns=_compile_patterns(
            r"\bapril\s+fool(?:'?s|s')?(?:\s+day)?\b",
        ),
    ),
    FestivitySpec(
        slug="world_book_day",
        label="World Book Day",
        default_term=3,
        is_summer=False,
        patterns=_compile_patterns(
            r"\bworld\s+book\s+day\b",
            r"\bsant\s+jordi\b",
            r"\bsaint\s+george(?:'?s)?\b",
            r"\bst\.?\s*george(?:'?s)?\b",
            r"\bd[ií]a\s+del\s+libro\b",
        ),
    ),
    FestivitySpec(
        slug="earth_day",
        label="Earth Day",
        default_term=3,
        is_summer=False,
        patterns=_compile_patterns(
            r"\bearth\s+day\b",
            r"\bd[ií]a\s+de\s+la\s+tierra\b",
        ),
    ),
    FestivitySpec(
        slug="mothers_day",
        label="Mother's Day",
        default_term=3,
        is_summer=False,
        patterns=_compile_patterns(
            r"\bmother(?:'?s|s')\s+day\b",
            r"\bd[ií]a\s+de\s+la\s+madre\b",
        ),
    ),
    FestivitySpec(
        slug="fathers_day",
        label="Father's Day",
        default_term=3,
        is_summer=False,
        patterns=_compile_patterns(
            r"\bfather(?:'?s|s')\s+day\b",
            r"\bd[ií]a\s+del\s+padre\b",
        ),
    ),
    FestivitySpec(
        slug="end_of_year",
        label="End of Year",
        default_term=3,
        is_summer=False,
        patterns=_compile_patterns(
            r"\bend\s+of\s+(?:the\s+)?(?:school\s+)?year\b",
            r"\bfin\s+de\s+curso\b",
            r"\bgraduation\s+(?:day|party|special)\b",
        ),
    ),
    # Term 4 (Summer Vacation)
    FestivitySpec(
        slug="summer",
        label="Summer",
        default_term=4,
        is_summer=True,
        patterns=_compile_patterns(
            r"\bsummer\s+(?:holidays?|vacation|review|pack|fun|special|camp|activities|break|workbook|plan)\b",
            r"\bvacaciones\s+de\s+verano\b",
            r"\brepaso\s+de\s+verano\b",
            r"\bverano\s+(?:especial|repaso|actividades)\b",
            r"^\s*summer\b",
        ),
    ),
)

CATALOG_BY_SLUG: dict[str, FestivitySpec] = {spec.slug: spec for spec in SEASONAL_CATALOG}

_SLUG_ALIASES: dict[str, str] = {
    "xmas": "christmas",
    "navidad": "christmas",
    "winter_holidays": "christmas",
    "winter_break": "christmas",
    "pascua": "easter",
    "semana_santa": "easter",
    "spring_break": "easter",
    "spring_holidays": "easter",
    "valentine": "valentines",
    "valentines_day": "valentines",
    "san_valentin": "valentines",
    "carnaval": "carnival",
    "pancake_day": "carnival",
    "st_patrick": "st_patricks",
    "st_patricks_day": "st_patricks",
    "saint_patricks": "st_patricks",
    "saint_patricks_day": "st_patricks",
    "guy_fawkes": "bonfire_night",
    "bonfire": "bonfire_night",
    "summer_review": "summer",
    "summer_holidays": "summer",
    "summer_vacation": "summer",
    "verano": "summer",
}

_NOISE_TITLE_WORDS = frozenset(
    {
        "festivity",
        "festividad",
        "special",
        "especial",
        "activity",
        "activities",
        "actividad",
        "actividades",
        "holiday",
        "holidays",
        "vacation",
        "vacations",
        "vacaciones",
        "unit",
        "unidad",
        "term",
        "trimestre",
        "t1",
        "t2",
        "t3",
        "t4",
        "fun",
        "pack",
        "review",
        "module",
        "the",
        "and",
        "de",
        "la",
        "el",
        "los",
        "las",
        "del",
    }
)


def normalize_season_slug(raw: str | None) -> str | None:
    """Normalize a raw season_tag / period_type string into a canonical lowercase slug."""
    if raw is None:
        return None
    text = unicodedata.normalize("NFKD", str(raw))
    ascii_text = "".join(ch for ch in text if not unicodedata.combining(ch))
    cleaned = ascii_text.strip().lower()
    if not cleaned:
        return None
    cleaned = re.sub(r"['’]", "", cleaned)
    cleaned = re.sub(r"[^a-z0-9_-]+", "_", cleaned)
    cleaned = re.sub(r"_+", "_", cleaned).strip("_-")
    if not cleaned:
        return None
    # Ensure leading ASCII letter
    if not cleaned[0].isalpha():
        cleaned = f"fest_{cleaned}"
    cleaned = cleaned[:40].rstrip("_-")
    if len(cleaned) < 2:
        return None
    cleaned = _SLUG_ALIASES.get(cleaned, cleaned)
    if not _SEASON_TAG_COMPILED.match(cleaned):
        return None
    return cleaned


def match_catalog_festivity(text: str) -> FestivitySpec | None:
    """Detect a known calendar festivity/vacation from unit or item text."""
    if not text:
        return None
    # Check Chinese New Year before generic New Year
    ordered = (
        CATALOG_BY_SLUG["chinese_new_year"],
        *(spec for spec in SEASONAL_CATALOG if spec.slug != "chinese_new_year"),
    )
    for spec in ordered:
        for pat in spec.patterns:
            if pat.search(text):
                return spec
    return None


def derive_dynamic_festivity_slug(title: str, code: str = "") -> str:
    """Derive a clean dynamic slug for an unrecognized festivity/vacation unit."""
    cleaned_title = re.sub(
        r"^(?:festivity|festividad|holiday|vacaciones?|special)\s*(?:t[1-4])?\s*[:\-–.]?\s*",
        "",
        title.strip(),
        flags=re.IGNORECASE,
    )
    # Use the part before '&', ':', '-' if present to keep slug concise
    primary_segment = re.split(r"[:&–—|]", cleaned_title)[0].strip()
    tokens = [
        tok
        for tok in re.findall(r"[a-zA-Z0-9]+", unicodedata.normalize("NFKD", primary_segment))
        if tok.lower() not in _NOISE_TITLE_WORDS
    ]
    candidate = "_".join(tokens[:4]) if tokens else primary_segment
    slug = normalize_season_slug(candidate)
    if slug:
        return slug
    code_slug = normalize_season_slug(code)
    return code_slug or "festivity"


def format_season_label(slug: str) -> str:
    """Return human-readable label for a canonical or dynamic season_tag."""
    spec = CATALOG_BY_SLUG.get(slug)
    if spec is not None:
        return spec.label
    words = [w for w in re.split(r"[_-]+", slug) if w]
    return " ".join(w.capitalize() for w in words) or "Festivity"


def infer_unit_seasonal_metadata(
    *,
    unit_type: str,
    term: int,
    season_tag: str | None,
    title: str,
    code: str = "",
) -> tuple[str, int, str | None]:
    """Normalize (unit_type, term, season_tag) consistently for a single unit.

    Rules:
    1. If title/code clearly matches a known festivity/vacation OR unit_type is
       'festivity'/'summer_review', guarantee matching unit_type, term, and season_tag.
    2. Never allow Halloween (or any other known festivity) to keep a mismatched
       season_tag like 'christmas'.
    3. Term 4 is reserved exclusively for 'summer_review' (season_tag='summer').
       Regular units ('book'/'bridging'/'phonics') are clamped to Terms 1-3 with
       season_tag=None.
    """
    norm_tag = normalize_season_slug(season_tag)
    combined = f"{title} {code.replace('_', ' ').replace('-', ' ')}"
    matched = match_catalog_festivity(combined)

    # Check if unit explicitly declares itself seasonal or matches a known festivity
    is_declared_seasonal = unit_type in ("festivity", "summer_review") or norm_tag is not None

    if unit_type == "summer_review" or norm_tag == "summer" or (
        matched is not None and matched.is_summer
    ):
        return "summer_review", 4, "summer"

    if matched is not None:
        # Known festivity in title/code always wins over missing or mismatched tag
        # (e.g. "Halloween Special" mistakenly tagged as "christmas" or None)
        return "festivity", matched.default_term, matched.slug

    if is_declared_seasonal:
        resolved_tag = norm_tag or derive_dynamic_festivity_slug(title, code)
        if resolved_tag == "summer":
            return "summer_review", 4, "summer"
        spec = CATALOG_BY_SLUG.get(resolved_tag)
        if spec is not None:
            return "festivity", spec.default_term, spec.slug
        safe_term = term if term in (1, 2, 3) else 1
        return "festivity", safe_term, resolved_tag

    # Regular academic unit (book / bridging / phonics)
    safe_term = term if term in (1, 2, 3) else 3
    return unit_type, safe_term, None


def _make_unique_unit_code(prefix: str, slug: str, used_codes: set[str]) -> str:
    clean_prefix = re.sub(r"[^A-Z0-9]", "", prefix.upper())[:12] or "CURR"
    slug_upper = re.sub(r"[^A-Z0-9]+", "_", slug.upper()).strip("_")[:20] or "FEST"
    base = (
        f"{clean_prefix}-SUMMER-REVIEW"
        if slug == "summer"
        else f"{clean_prefix}-FEST-{slug_upper}"
    )[:46]
    candidate = base
    suffix = 2
    while candidate in used_codes:
        candidate = f"{base[:42]}-{suffix}"
        suffix += 1
    used_codes.add(candidate)
    return candidate


def normalize_seed_dict_seasonal_units(seed_dict: dict[str, Any]) -> dict[str, Any]:
    """Normalize all units and extract misplaced festivity/vacation items in a seed dict.

    Guarantees:
    - Every unit whose title/code or type is a festivity/vacation gets the exact
      ``unit_type`` ('festivity' or 'summer_review'), canonical/dynamic ``season_tag``,
      and appropriate ``term`` (1/2/3/4).
    - If a regular unit ('book'/'bridging'/'phonics') mixes in individual items whose
      titles clearly belong to a calendar festivity/vacation (e.g. Halloween, Christmas,
      Easter, Carnival, Summer Review), those items are moved into a dedicated festivity/
      summer unit for that specific ``season_tag`` while preserving every existing item
      and unit code (no unit is ever left empty).
    - Regular units never end up in Term 4 (Summer).
    """
    if not isinstance(seed_dict, dict) or not isinstance(seed_dict.get("units"), list):
        return seed_dict

    normalized = copy.deepcopy(seed_dict)
    raw_units: list[dict[str, Any]] = [
        u for u in normalized["units"] if isinstance(u, dict)
    ]
    profile_code = str((normalized.get("profile") or {}).get("code", "CURR"))
    used_unit_codes: set[str] = {
        str(u.get("code", "")) for u in raw_units if u.get("code")
    }

    # First pass: normalize unit-level metadata
    for unit in raw_units:
        u_type = str(unit.get("unit_type", "book"))
        try:
            u_term = int(unit.get("term", 1))
        except (TypeError, ValueError):
            u_term = 1
        u_tag = unit.get("season_tag")
        u_title = str(unit.get("title", ""))
        u_code = str(unit.get("code", ""))

        new_type, new_term, new_tag = infer_unit_seasonal_metadata(
            unit_type=u_type,
            term=u_term,
            season_tag=str(u_tag) if u_tag is not None else None,
            title=u_title,
            code=u_code,
        )
        unit["unit_type"] = new_type
        unit["term"] = new_term
        unit["season_tag"] = new_tag

    # Index existing seasonal units by season_tag so split items can join them cleanly
    seasonal_unit_by_tag: dict[str, dict[str, Any]] = {}
    for unit in raw_units:
        tag = unit.get("season_tag")
        if tag and unit.get("unit_type") in ("festivity", "summer_review"):
            seasonal_unit_by_tag.setdefault(str(tag), unit)

    # Second pass: inspect items inside regular units for misplaced festivity/vacation activities
    extra_units: list[dict[str, Any]] = []
    for unit in raw_units:
        if unit.get("unit_type") in ("festivity", "summer_review"):
            continue
        items = unit.get("items")
        if not isinstance(items, list) or not items:
            continue

        regular_items: list[dict[str, Any]] = []
        festivity_buckets: dict[str, tuple[FestivitySpec, list[dict[str, Any]]]] = {}

        for item in items:
            if not isinstance(item, dict):
                continue
            item_text = f"{item.get('title', '')} {str(item.get('code', '')).replace('_', ' ').replace('-', ' ')}"
            matched = match_catalog_festivity(item_text)
            if matched is not None:
                bucket = festivity_buckets.setdefault(matched.slug, (matched, []))
                bucket[1].append(item)
            else:
                regular_items.append(item)

        if not festivity_buckets:
            continue

        if not regular_items and len(festivity_buckets) == 1:
            # Entire unit was actually a single festivity/vacation unit: convert in place!
            spec, _ = next(iter(festivity_buckets.values()))
            unit["unit_type"] = "summer_review" if spec.is_summer else "festivity"
            unit["term"] = spec.default_term
            unit["season_tag"] = spec.slug
            seasonal_unit_by_tag.setdefault(spec.slug, unit)
            continue

        if not regular_items:
            # All items are festivities from multiple different holidays: keep first festivity
            # on the original unit (preserving its unit code) and split the rest.
            ordered_buckets = list(festivity_buckets.values())
            first_spec, first_items = ordered_buckets[0]
            unit["unit_type"] = "summer_review" if first_spec.is_summer else "festivity"
            unit["term"] = first_spec.default_term
            unit["season_tag"] = first_spec.slug
            unit["items"] = first_items
            seasonal_unit_by_tag.setdefault(first_spec.slug, unit)
            remaining_buckets = ordered_buckets[1:]
        else:
            unit["items"] = regular_items
            remaining_buckets = list(festivity_buckets.values())

        for spec, moved_items in remaining_buckets:
            target = seasonal_unit_by_tag.get(spec.slug)
            if target is None:
                new_code = _make_unique_unit_code(
                    profile_code, spec.slug, used_unit_codes
                )
                target = {
                    "code": new_code,
                    "title": (
                        f"Summer: {spec.label} Review"
                        if spec.is_summer
                        else f"Festivity T{spec.default_term}: {spec.label}"
                    ),
                    "unit_type": "summer_review" if spec.is_summer else "festivity",
                    "term": spec.default_term,
                    "season_tag": spec.slug,
                    "sort_order": 90 + len(extra_units),
                    "paired_unit_code": None,
                    "items": [],
                }
                seasonal_unit_by_tag[spec.slug] = target
                extra_units.append(target)

            existing_items = target.setdefault("items", [])
            next_order = (
                max((int(i.get("sort_order", 0)) for i in existing_items), default=0) + 1
            )
            for moved in moved_items:
                moved["sort_order"] = next_order
                next_order += 1
                existing_items.append(moved)

    normalized["units"] = raw_units + extra_units
    return normalized
