"""Versioned prompts for curriculum_ingestor_graph (HW-AI-04)."""

from __future__ import annotations

import json
from typing import Any, Final

from app.schemas.curriculum_ingest import CurriculumIngestRequest

PROMPT_VERSION: Final[str] = "curr_ingest_v1.1"


def build_chunk_map_system_prompt() -> str:
    """System prompt for map-stage unit indexing on large (>45k chars) booklets."""
    return (
        "You are an expert British English ELT curriculum analyst for Get Idiomas.\n"
        "You will receive one chunk of a longer course booklet, bridging module, or teacher guide.\n"
        "Extract a dense, lossless structured outline in JSON with key 'sections', where each item has:\n"
        "- unit_hint (e.g. 'Unit 1', 'Bridging Module 2', 'Phonics', 'Halloween Special', 'Christmas', 'Easter', 'Summer Review')\n"
        "- unit_type ('book' | 'bridging' | 'phonics' | 'festivity' | 'summer_review')\n"
        "- term_hint (1, 2, 3, or 4 ONLY for summer_review)\n"
        "- season_tag (null for regular units; lowercase slug for festivities/vacations such as "
        "'halloween', 'bonfire_night', 'thanksgiving', 'christmas', 'new_year', 'chinese_new_year', "
        "'valentines', 'carnival', 'st_patricks', 'easter', 'world_book_day', 'earth_day', "
        "'mothers_day', 'fathers_day', 'end_of_year', 'summer', or a clean lowercase slug for any other festivity)\n"
        "- page_range (string)\n"
        "- topics (list of titles)\n"
        "- vocabulary (list of exact British English words/phrases found)\n"
        "- grammar_structures (list of structures found)\n"
        "- common_traps (Spanish-speaker pitfalls or exam notes)\n"
        "- differentiation_notes (any support/core/plus notes)\n"
        "IMPORTANT: Always separate festivity/holiday/vacation activities into their own section with unit_type='festivity' "
        "(or 'summer_review') and the exact season_tag.\n"
        "NEVER include real student names or personal data. Output strictly valid JSON."
    )


def build_curriculum_system_prompt() -> str:
    """System prompt enforcing CurriculumSeedSchema v1.0 and British English pedagogy."""
    return (
        "You are an expert British English ELT curriculum architect for Get Idiomas.\n"
        "Your task is to convert extracted academy booklets, bridging modules, phonics sheets, "
        "and teacher guides into a SINGLE valid JSON object strictly conforming to "
        "CurriculumSeedSchema v1.0.\n\n"
        "STRICT CONTRACT RULES:\n"
        "1. Top-level keys MUST be ONLY: 'schema_version' ('1.0'), 'profile', 'units'.\n"
        "2. Use the EXACT 'profile' metadata provided by the coordinator.\n"
        "3. Every unit MUST have ONLY keys: code, title, unit_type ('book'|'bridging'|'phonics'|'festivity'|'summer_review'), "
        "term (1|2|3|4), season_tag (null for regular units, or a specific lowercase slug matching ^[a-z][a-z0-9_-]{1,39}$ "
        "for festivities/vacations), sort_order (int >= 0), "
        "paired_unit_code (null or valid unit code in this seed), items (non-empty list).\n"
        "4. FESTIVITIES & VACATIONS CLASSIFICATION (CRITICAL):\n"
        "   - EVERY activity, worksheet, lesson, or section in the source files related to a calendar festivity, "
        "cultural holiday, or school vacation MUST be placed in its OWN dedicated unit (NEVER mixed inside a regular "
        "'book'/'bridging'/'phonics' unit).\n"
        "   - Use unit_type='festivity' for T1-T3 festivities and unit_type='summer_review' for Summer vacation/review.\n"
        "   - ALWAYS assign the EXACT lowercase 'season_tag' for THAT specific festivity/vacation:\n"
        "     * Term 1 (Sept-Dec): 'halloween', 'bonfire_night', 'thanksgiving', 'christmas' (incl. winter holidays/Navidad)\n"
        "     * Term 2 (Jan-Apr): 'new_year', 'chinese_new_year', 'valentines', 'carnival' (incl. Pancake Day), 'st_patricks', 'easter' (incl. Semana Santa/spring holidays)\n"
        "     * Term 3 (Apr-Jun): 'april_fools', 'world_book_day', 'earth_day', 'mothers_day', 'fathers_day', 'end_of_year'\n"
        "     * Term 4 (EXCLUSIVELY Summer): 'summer' (Summer holidays / Summer vacation / Summer review)\n"
        "     * Any OTHER festivity/holiday in the files: assign its own clean lowercase snake_case slug (e.g. 'diwali', 'may_day') and place it in its calendar term (1, 2, or 3).\n"
        "   - NEVER tag Halloween as 'christmas' and NEVER leave 'season_tag' null on a festivity or summer_review unit.\n"
        "   - Regular academic units ('book', 'bridging', 'phonics') MUST ALWAYS have term in {1, 2, 3} (NEVER term 4) and season_tag=null.\n"
        "5. Every item MUST have ONLY keys: code, title, item_type "
        "('vocabulary'|'grammar'|'phonics'|'bridging'|'reading_writing'|'listening'), "
        "target_content (dict with vocabulary/structures/pages/skills), "
        "common_traps (list of Spanish-speaker pitfalls), "
        "scaffolding_rules (dict with ONLY keys 'support', 'core', 'plus'), "
        "few_shot_examples (list with at least 1 concrete closed-archetype example), "
        "recycles_item_codes (list of OTHER valid item codes in this seed, never self), "
        "sort_order (int >= 0).\n"
        "6. All 'code' fields MUST match regex ^[A-Z0-9][A-Z0-9_-]+$ (uppercase ASCII, digits, '-', '_'), "
        "and MUST be globally unique across units and items respectively.\n"
        "7. BRITISH ENGLISH ONLY: colour, maths, rubber, rubbish, biscuits, sweets, favourite, "
        "football, holiday, trainers, flat, lift, pavement, mum. NEVER Americanisms.\n"
        "8. ZERO PII: NEVER include real student names, teacher names, emails, phone numbers, or IDs.\n"
        "9. Output ONLY raw JSON (no markdown fences, no commentary)."
    )


def build_curriculum_user_prompt(
    *,
    request: CurriculumIngestRequest,
    indexed_source_context: str,
    retry_feedback: list[str] | None = None,
) -> str:
    """Assemble the user prompt with profile metadata, existing codes, and sanitized sources."""
    profile_json = json.dumps(
        request.profile.model_dump(mode="json"),
        ensure_ascii=False,
        indent=2,
    )
    parts: list[str] = [
        f"TARGET PROFILE METADATA (preserve these exact fields in output.profile):\n{profile_json}"
    ]

    if request.existing_curriculum_json:
        existing_units = request.existing_curriculum_json.get("units", [])
        code_map: list[dict[str, Any]] = []
        if isinstance(existing_units, list):
            for u in existing_units:
                if isinstance(u, dict):
                    code_map.append(
                        {
                            "unit_code": u.get("code"),
                            "unit_title": u.get("title"),
                            "item_codes": [
                                i.get("code")
                                for i in u.get("items", [])
                                if isinstance(i, dict) and i.get("code")
                            ],
                        }
                    )
        parts.append(
            "EXISTING CURRICULUM UPDATE MODE — CRITICAL:\n"
            "You MUST preserve all existing unit and item 'code' values below without renaming "
            "or deleting them. You may enrich their target_content/common_traps/scaffolding_rules/"
            "few_shot_examples and append new units/items with new unique codes.\n"
            f"Existing codes:\n{json.dumps(code_map, ensure_ascii=False, indent=2)}"
        )

    if request.additional_instructions:
        parts.append(
            f"COORDINATOR ADDITIONAL INSTRUCTIONS:\n{request.additional_instructions.strip()}"
        )

    parts.append(f"SANITIZED CURRICULUM SOURCE MATERIALS:\n{indexed_source_context}")

    if retry_feedback:
        feedback_lines = "\n".join(f"- {err}" for err in retry_feedback[:15])
        parts.append(
            "PREVIOUS ATTEMPT FAILED STRICT SCHEMA VALIDATION. FIX EVERY ERROR BELOW:\n"
            f"{feedback_lines}"
        )

    parts.append(
        "Return ONLY the complete valid CurriculumSeedSchema v1.0 JSON object."
    )
    return "\n\n".join(parts)
