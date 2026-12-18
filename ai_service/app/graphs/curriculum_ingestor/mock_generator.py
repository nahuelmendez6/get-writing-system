"""Deterministic offline mock generator for curriculum_ingestor_graph (HW-AI-04).

Produces a valid, rich CurriculumSeedSchema v1.0 from extracted sanitized text
with zero external LLM calls (used in CI, unit tests, and CLI ``--mock``).
"""

from __future__ import annotations

import copy
import re
from typing import Any

from app.graphs.curriculum_ingestor.seasonal_taxonomy import (
    find_all_catalog_festivities,
)
from app.schemas.curriculum_ingest import CurriculumIngestRequest

_UNIT_HEADER_RE = re.compile(
    r"(?im)^(?:#{1,4}\s*)?(?:unit|unidad)\s+(\d{1,2})\s*[:\-–.]?\s*([^\n]{0,80})"
)
_BRIDGING_HEADER_RE = re.compile(
    r"(?im)^(?:#{1,4}\s*)?bridging\s+module\s+(\d{1,2})\s*[:\-–.]?\s*([^\n]{0,80})"
)


def _normalize_code_prefix(profile_code: str) -> str:
    cleaned = re.sub(r"[^A-Z0-9]", "", profile_code.upper())
    return cleaned[:12] or "CURR"


def _extract_sample_words(text: str, limit: int = 8) -> list[str]:
    candidates = re.findall(r"\b[a-z]{4,14}\b", text.lower())
    stop = {
        "that",
        "this",
        "with",
        "from",
        "have",
        "they",
        "their",
        "there",
        "about",
        "which",
        "page",
        "unit",
        "student",
        "redacted",
        "teacher",
        "guide",
        "module",
        "booklet",
    }
    words: list[str] = []
    seen: set[str] = set()
    for word in candidates:
        if word not in stop and word not in seen:
            seen.add(word)
            words.append(word)
        if len(words) >= limit:
            break
    return words or ["school", "classroom", "friends", "weekend"]


def _build_mock_item(
    *,
    code: str,
    title: str,
    item_type: str,
    vocab: list[str],
    sort_order: int,
    recycles: list[str] | None = None,
) -> dict[str, Any]:
    word = vocab[0] if vocab else "classroom"
    return {
        "code": code,
        "title": title,
        "item_type": item_type,
        "target_content": {
            "vocabulary": vocab,
            "structures": [f"Practice target language around {word}"],
            "british_english": True,
        },
        "common_traps": [
            "Avoid literal Spanish word-for-word translation.",
            "Check British English spelling (colour, maths, favourite).",
        ],
        "scaffolding_rules": {
            "support": "Use 3 visual/short options and guided word bank chips.",
            "core": "Standard 4-option multiple choice or fill-blank with word bank.",
            "plus": "Include sentence unscrambling or short controlled recall.",
        },
        "few_shot_examples": [
            {
                "archetype": "multiple_choice",
                "prompt": f"Choose the best word to complete the sentence about {title.lower()}.",
                "options": [word, "holiday", "biscuits"],
                "correct_option_index": 0,
            }
        ],
        "recycles_item_codes": list(recycles or []),
        "sort_order": sort_order,
    }


def generate_mock_curriculum_seed(
    request: CurriculumIngestRequest,
    extracted_documents: list[dict[str, Any]],
) -> dict[str, Any]:
    """Generate a valid CurriculumSeedSchema dict from extracted documents."""
    profile_dict = request.profile.model_dump(mode="json")

    # If existing_curriculum_json is given, preserve all existing units/items cleanly
    if request.existing_curriculum_json and isinstance(
        request.existing_curriculum_json.get("units"), list
    ):
        merged = copy.deepcopy(request.existing_curriculum_json)
        merged["schema_version"] = "1.0"
        merged["profile"] = profile_dict
        existing_units = merged["units"]
        existing_unit_codes = {
            u.get("code") for u in existing_units if isinstance(u, dict)
        }
        existing_item_codes = {
            i.get("code")
            for u in existing_units
            if isinstance(u, dict)
            for i in u.get("items", [])
            if isinstance(i, dict)
        }
        prefix = _normalize_code_prefix(request.profile.code)
        new_unit_code = f"{prefix}-U-NEW1"
        new_item_code = f"{prefix}-U-NEW1-V1"
        if (
            new_unit_code not in existing_unit_codes
            and new_item_code not in existing_item_codes
        ):
            combined_text = "\n".join(
                str(d.get("clean_text", "")) for d in extracted_documents
            )
            vocab = _extract_sample_words(combined_text)
            existing_units.append(
                {
                    "code": new_unit_code,
                    "title": "New Imported Extension Unit",
                    "unit_type": "book",
                    "term": 3,
                    "sort_order": len(existing_units) + 1,
                    "paired_unit_code": None,
                    "items": [
                        _build_mock_item(
                            code=new_item_code,
                            title="Imported Vocabulary & Review",
                            item_type="vocabulary",
                            vocab=vocab,
                            sort_order=1,
                        )
                    ],
                }
            )
        return merged

    prefix = _normalize_code_prefix(request.profile.code)
    units: list[dict[str, Any]] = []
    seen_unit_codes: set[str] = set()
    first_item_code: str | None = None

    # Detect book units and bridging modules from extracted text / filenames
    for doc in extracted_documents:
        role = str(doc.get("doc_role", "other"))
        filename = str(doc.get("filename", "document"))
        text = str(doc.get("clean_text", ""))
        vocab = _extract_sample_words(text)

        if role == "bridging":
            bm_match = re.search(r"module\s*(\d+)", filename, re.IGNORECASE)
            num = int(bm_match.group(1)) if bm_match else len(units) + 1
            unit_code = f"{prefix}-BM{num}"
            if unit_code in seen_unit_codes:
                unit_code = f"{prefix}-BM{len(units) + 1}"
            seen_unit_codes.add(unit_code)
            title_clean = re.sub(r"\.[^.]+$", "", filename).strip()
            item_code = f"{unit_code}-BR1"
            units.append(
                {
                    "code": unit_code,
                    "title": title_clean[:200],
                    "unit_type": "bridging",
                    "term": min(3, max(1, ((num - 1) // 2) + 1)),
                    "sort_order": len(units) + 1,
                    "paired_unit_code": None,
                    "items": [
                        _build_mock_item(
                            code=item_code,
                            title=f"{title_clean[:120]} — Exam Practice",
                            item_type="bridging",
                            vocab=vocab,
                            sort_order=1,
                            recycles=[first_item_code] if first_item_code else [],
                        )
                    ],
                }
            )
            if first_item_code is None:
                first_item_code = item_code
        elif role == "phonics":
            unit_code = f"{prefix}-PH{len(units) + 1}"
            seen_unit_codes.add(unit_code)
            item_code = f"{unit_code}-PH1"
            units.append(
                {
                    "code": unit_code,
                    "title": "Phonics Sounds & Blending",
                    "unit_type": "phonics",
                    "term": 1,
                    "sort_order": len(units) + 1,
                    "paired_unit_code": None,
                    "items": [
                        _build_mock_item(
                            code=item_code,
                            title="Core Phonics Grapheme Recognition",
                            item_type="phonics",
                            vocab=vocab,
                            sort_order=1,
                        )
                    ],
                }
            )
            if first_item_code is None:
                first_item_code = item_code
        else:
            # Look for explicit Unit headers in booklet/syllabus
            found_units = list(_UNIT_HEADER_RE.finditer(text))[:4]
            if found_units:
                for idx, match in enumerate(found_units, start=1):
                    u_num = int(match.group(1))
                    u_suffix = match.group(2).strip(" :-–.") or f"Topic {u_num}"
                    unit_code = f"{prefix}-U{u_num}"
                    if unit_code in seen_unit_codes:
                        continue
                    seen_unit_codes.add(unit_code)
                    v_code = f"{unit_code}-V1"
                    g_code = f"{unit_code}-G1"
                    items = [
                        _build_mock_item(
                            code=v_code,
                            title=f"Unit {u_num} Vocabulary: {u_suffix[:80]}",
                            item_type="vocabulary",
                            vocab=vocab,
                            sort_order=1,
                        ),
                        _build_mock_item(
                            code=g_code,
                            title=f"Unit {u_num} Grammar: {u_suffix[:80]}",
                            item_type="grammar",
                            vocab=vocab,
                            sort_order=2,
                            recycles=[first_item_code] if first_item_code else [],
                        ),
                    ]
                    if first_item_code is None:
                        first_item_code = v_code
                    units.append(
                        {
                            "code": unit_code,
                            "title": f"Unit {u_num}: {u_suffix[:150]}",
                            "unit_type": "book",
                            "term": min(3, max(1, ((idx - 1) // 2) + 1)),
                            "sort_order": len(units) + 1,
                            "paired_unit_code": None,
                            "items": items,
                        }
                    )

            # Also check for Bridging headers inside a single combined document
            for bm_match in list(_BRIDGING_HEADER_RE.finditer(text))[:2]:
                b_num = int(bm_match.group(1))
                b_title = bm_match.group(2).strip(" :-–.") or f"Module {b_num}"
                b_code = f"{prefix}-BM{b_num}"
                if b_code in seen_unit_codes:
                    continue
                seen_unit_codes.add(b_code)
                item_code = f"{b_code}-BR1"
                units.append(
                    {
                        "code": b_code,
                        "title": f"Bridging Module {b_num}: {b_title[:150]}",
                        "unit_type": "bridging",
                        "term": min(3, max(1, b_num)),
                        "sort_order": len(units) + 1,
                        "paired_unit_code": None,
                        "items": [
                            _build_mock_item(
                                code=item_code,
                                title=f"Bridging Module {b_num} Skills",
                                item_type="bridging",
                                vocab=vocab,
                                sort_order=1,
                                recycles=[first_item_code] if first_item_code else [],
                            )
                        ],
                    }
                )

            # Detect any calendar festivities or vacations mentioned in this document
            for spec in find_all_catalog_festivities(f"{filename}\n{text}"):
                slug_code = re.sub(r"[^A-Z0-9]+", "_", spec.slug.upper()).strip("_")[:18]
                fest_unit_code = (
                    f"{prefix}-SUMMER-REVIEW"
                    if spec.is_summer
                    else f"{prefix}-FEST-{slug_code}"
                )
                if fest_unit_code in seen_unit_codes:
                    continue
                seen_unit_codes.add(fest_unit_code)
                fest_item_code = f"{fest_unit_code}-V1"
                units.append(
                    {
                        "code": fest_unit_code,
                        "title": (
                            f"Summer: {spec.label} Review"
                            if spec.is_summer
                            else f"Festivity T{spec.default_term}: {spec.label}"
                        ),
                        "unit_type": "summer_review" if spec.is_summer else "festivity",
                        "term": spec.default_term,
                        "season_tag": spec.slug,
                        "sort_order": 90 + len(units),
                        "paired_unit_code": None,
                        "items": [
                            _build_mock_item(
                                code=fest_item_code,
                                title=f"{spec.label} Vocabulary & Activities",
                                item_type="vocabulary",
                                vocab=vocab,
                                sort_order=1,
                                recycles=[first_item_code] if first_item_code else [],
                            )
                        ],
                    }
                )
                if first_item_code is None:
                    first_item_code = fest_item_code

    if not units:
        combined_text = "\n".join(
            str(d.get("clean_text", "")) for d in extracted_documents
        )
        vocab = _extract_sample_words(combined_text)
        u_code = f"{prefix}-U1"
        v_code = f"{u_code}-V1"
        g_code = f"{u_code}-G1"
        units.append(
            {
                "code": u_code,
                "title": f"{request.profile.name[:120]} — Unit 1",
                "unit_type": "book",
                "term": 1,
                "sort_order": 1,
                "paired_unit_code": None,
                "items": [
                    _build_mock_item(
                        code=v_code,
                        title="Core Vocabulary",
                        item_type="vocabulary",
                        vocab=vocab,
                        sort_order=1,
                    ),
                    _build_mock_item(
                        code=g_code,
                        title="Core Grammar Structures",
                        item_type="grammar",
                        vocab=vocab,
                        sort_order=2,
                        recycles=[v_code],
                    ),
                ],
            }
        )

    # Pair bridging modules to book units if both exist
    book_codes = [u["code"] for u in units if u["unit_type"] == "book"]
    if book_codes:
        b_idx = 0
        for u in units:
            if u["unit_type"] == "bridging" and b_idx < len(book_codes):
                u["paired_unit_code"] = book_codes[b_idx]
                b_idx += 1

    return {
        "schema_version": "1.0",
        "profile": profile_dict,
        "units": units,
    }
