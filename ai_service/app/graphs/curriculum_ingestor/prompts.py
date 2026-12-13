"""Versioned prompts for curriculum_ingestor_graph (HW-AI-04)."""

from __future__ import annotations

import json
from typing import Any, Final

from app.schemas.curriculum_ingest import CurriculumIngestRequest

PROMPT_VERSION: Final[str] = "curr_ingest_v1.0"


def build_chunk_map_system_prompt() -> str:
    """System prompt for map-stage unit indexing on large (>45k chars) booklets."""
    return (
        "You are an expert British English ELT curriculum analyst for Get Idiomas.\n"
        "You will receive one chunk of a longer course booklet, bridging module, or teacher guide.\n"
        "Extract a dense, lossless structured outline in JSON with key 'sections', where each item has:\n"
        "- unit_hint (e.g. 'Unit 1', 'Bridging Module 2', 'Phonics', 'Term 1')\n"
        "- unit_type ('book' | 'bridging' | 'phonics')\n"
        "- term_hint (1, 2, or 3)\n"
        "- page_range (string)\n"
        "- topics (list of titles)\n"
        "- vocabulary (list of exact British English words/phrases found)\n"
        "- grammar_structures (list of structures found)\n"
        "- common_traps (Spanish-speaker pitfalls or exam notes)\n"
        "- differentiation_notes (any support/core/plus notes)\n"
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
        "term (1|2|3|4), season_tag (optional null|'christmas'|'easter'|'summer'), sort_order (int >= 0), "
        "paired_unit_code (null or valid unit code in this seed), items (non-empty list).\n"
        "4. Every item MUST have ONLY keys: code, title, item_type "
        "('vocabulary'|'grammar'|'phonics'|'bridging'|'reading_writing'|'listening'), "
        "target_content (dict with vocabulary/structures/pages/skills), "
        "common_traps (list of Spanish-speaker pitfalls), "
        "scaffolding_rules (dict with ONLY keys 'support', 'core', 'plus'), "
        "few_shot_examples (list with at least 1 concrete closed-archetype example), "
        "recycles_item_codes (list of OTHER valid item codes in this seed, never self), "
        "sort_order (int >= 0).\n"
        "5. All 'code' fields MUST match regex ^[A-Z0-9][A-Z0-9_-]+$ (uppercase ASCII, digits, '-', '_'), "
        "and MUST be globally unique across units and items respectively.\n"
        "6. BRITISH ENGLISH ONLY: colour, maths, rubber, rubbish, biscuits, sweets, favourite, "
        "football, holiday, trainers, flat, lift, pavement, mum. NEVER Americanisms.\n"
        "7. ZERO PII: NEVER include real student names, teacher names, emails, phone numbers, or IDs.\n"
        "8. Output ONLY raw JSON (no markdown fences, no commentary)."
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
