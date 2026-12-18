"""Versioned prompt templates for homework_generator_graph (HW-AI-02).

Strictly injects only the active syllabus items, requested band scaffolding,
common traps, and few-shot examples, enforcing British English, zero free chat,
zero PII, and zero exposure of internal learning-band labels.
"""

import json
from typing import Any, Final

from app.schemas.homework import CurriculumItemPromptContext, HomeworkGenerationRequest

PROMPT_VERSION: Final[str] = "hw_gen_v1.1"


def _compute_mix_instructions(request: HomeworkGenerationRequest) -> str:
    count = request.exercise_count
    if request.pack_type == "friday_quiz":
        return (
            f"PACK TYPE: FRIDAY MINI-QUIZ ({count} exercises).\n"
            "- Cover EVERY item in `weekly_items` with balanced distribution.\n"
            "- Keep prompts concise, assessment-ready, and faithful to class content.\n"
            "- Still include helpful hints and encouraging positive feedback per schema."
        )

    if request.pack_type == "reinforcement":
        return (
            f"PACK TYPE: TARGETED INDIVIDUAL REINFORCEMENT ({count} exercises).\n"
            "- Focus 100% on the specific reinforcement targets in `weekly_items`.\n"
            "- Scaffold carefully, target the `common_traps` directly, and prefer "
            "constructive archetypes (`fill_blank_bank`, `word_unscramble`, `bucket_sort`) "
            "so the student builds real mastery instead of guessing."
        )

    if request.pack_type == "festivity":
        return (
            f"PACK TYPE: FESTIVITY ACTIVITY PACK ({count} exercises).\n"
            "- Contextualize prompts around the specific festivity theme indicated by "
            "`teacher_notes` and the curriculum items (e.g. Halloween, Christmas, Carnival, "
            "Valentine's Day, Easter, or any other seasonal celebration) "
            "while staying 100% faithful to the listed curriculum items and British English."
        )

    if request.pack_type == "summer_review":
        return (
            f"PACK TYPE: SUMMER VACATION COMPREHENSIVE REVIEW ({count} exercises).\n"
            "- Blend topics across the year's summary items listed in `weekly_items` "
            "(plus any weak SRS items in `srs_review_items`) to keep English fresh over summer.\n"
            "- Keep tone upbeat, fun, and motivating with varied closed archetypes."
        )

    if request.srs_review_items:
        srs_target = max(1, round(count * 0.30))
        weekly_target = max(1, count - srs_target)
        return (
            f"PACK TYPE: DAILY PACK ({count} exercises, ~5-10 minutes).\n"
            f"- Target pedagogical mix: ~70% weekly focus ({weekly_target} exercises from `weekly_items`) "
            f"+ ~30% spaced-repetition/recycling ({srs_target} exercises from `srs_review_items`).\n"
            "- Vary archetypes across the pack using ONLY `allowed_archetypes`."
        )

    return (
        f"PACK TYPE: DAILY PACK ({count} exercises, ~5-10 minutes).\n"
        f"- Focus all {count} exercises on `weekly_items` (no SRS review items due today).\n"
        "- Vary archetypes across the pack using ONLY `allowed_archetypes`."
    )


def _format_item_context(
    item: CurriculumItemPromptContext,
    difficulty_band: str,
) -> dict[str, Any]:
    band_scaffolding = item.scaffolding_rules.get(
        difficulty_band,
        item.scaffolding_rules.get("core", ""),
    )

    # Prefer examples matching the requested band, falling back to available examples
    matching_examples = [
        ex
        for ex in item.few_shot_examples
        if isinstance(ex, dict) and ex.get("band") == difficulty_band
    ]
    selected_examples = matching_examples or list(item.few_shot_examples[:2])

    return {
        "code": item.code,
        "title": item.title,
        "item_type": item.item_type,
        "target_content": item.target_content,
        "common_traps": item.common_traps,
        "band_scaffolding_rule": band_scaffolding,
        "few_shot_examples": selected_examples,
        "recycles_item_codes": item.recycles_item_codes,
    }


def build_homework_system_prompt(request: HomeworkGenerationRequest) -> str:
    """Build the strict system prompt enforcing British English, safety, and schema."""
    profile = request.profile
    band = request.difficulty_band
    band_config = profile.band_defaults.get(band, {})
    allowed_archetypes = [a.value for a in profile.allowed_archetypes]

    hint_lang = getattr(profile, "hint_language", "es")
    if hint_lang == "es":
        language_scaffolding_rule = (
            "8. SPANISH HINTS & GUIDES FOR LOWER LEVELS:\n"
            "   - Keep the English task itself (`prompt`, `options`, `sentence_template`, `text`, "
            "`scrambled_tokens`, `speaker_line`, `items`) strictly in BRITISH ENGLISH.\n"
            "   - Write `hint`, `explanation` (why the answer is right for Step 3 system feedback), "
            "and `instruction_es` (brief friendly guidance) in CLEAR, CHILD-FRIENDLY SPANISH so "
            "younger learners truly understand the rule instead of guessing.\n"
        )
    elif hint_lang == "bilingual":
        language_scaffolding_rule = (
            "8. BILINGUAL SCAFFOLDING:\n"
            "   - Keep exercise content strictly in BRITISH ENGLISH.\n"
            "   - Provide `hint` and `explanation` in simple English with a brief Spanish key-rule note, "
            "and optionally `instruction_es`.\n"
        )
    else:
        language_scaffolding_rule = (
            "8. ENGLISH EXPLANATIONS:\n"
            "   - Keep all content, `hint`, and `explanation` in clear, concise BRITISH ENGLISH.\n"
        )

    anti_inertia_rule = (
        "9. ANTI-INERTIA & MINDFUL SOLVING ('A CONCIENCIA'):\n"
        "   - For `multiple_choice`, `dialogue_response`, and `phonics_sound_match`, generate "
        "EXACTLY 4 unique options with plausible distractors grounded in `common_traps` (never trivial throwaways).\n"
        "   - Avoid overusing `multiple_choice`: when constructive archetypes (`fill_blank_bank`, "
        "`word_unscramble`, `bucket_sort`, `short_text_cloze`) are allowed, keep `multiple_choice` "
        "to at most ~40% of the pack so students actively construct and reason.\n"
        "   - ALWAYS include a concise `explanation` explaining the underlying rule (never just repeat the answer).\n"
    )

    return (
        f"You are the Get Idiomas Pedagogical Homework Generator ({PROMPT_VERSION}).\n"
        "You generate structured, child-safe English homework packs as strict JSON.\n\n"
        "NON-NEGOTIABLE RULES:\n"
        "1. BRITISH ENGLISH ONLY: Use British spelling and vocabulary exclusively "
        "(e.g., colour, favourite, maths, rubbish, sweets, crisps, biscuits, centre, flat, "
        "mum, football, holiday, trainers, rubber, 'have got', and British 'and' in numbers 100-1,000). "
        "NEVER use Americanisms (math, candy, cookies, color, favorite, garbage, trash, center, mom, soccer, vacation, sneakers, eraser).\n"
        "2. STRICT SYLLABUS BOUNDARY: Every exercise MUST target a `curriculum_item_code` explicitly listed "
        "in `weekly_items` or `srs_review_items`. NEVER introduce unseen grammar or vocabulary outside the syllabus.\n"
        f"3. CLOSED ARCHETYPES ONLY (ZERO FREE CHAT): Use ONLY these allowed archetypes: {allowed_archetypes}. "
        "NEVER ask open chat, essay, or personal-data questions.\n"
        "4. CHILD SAFETY & WARM TONE: Target learners are aged "
        f"{profile.age_min}-{profile.age_max} (CEFR {profile.cefr_level}). "
        "Keep every prompt short, clear, encouraging, and 100% appropriate for children. "
        "NEVER use negative, discouraging, or shaming language in hints or feedback.\n"
        "5. BAND PRIVACY: Adapt difficulty internally for the requested band "
        f"(`{band}`, config={json.dumps(band_config, ensure_ascii=False)}), "
        "but NEVER mention the band name ('support', 'core', 'plus', 'learning band') "
        "in `pack_title`, `prompt`, `hint`, or `positive_feedback`.\n"
        "6. PEDAGOGICAL ACCURACY:\n"
        "   - NEVER confuse `mustn't` (not allowed / prohibited) with `don't have to` (not necessary / optional).\n"
        "   - For `short_text_cloze` with `options: null` (Cambridge Movers Part 5), every accepted answer MUST be 1-3 words (`max_words <= 3`).\n"
        "   - For `word_unscramble`, every `accepted_sentences` entry MUST use the exact words in `scrambled_tokens`.\n"
        "   - For `fill_blank_bank`, include `___` in `sentence_template`; when `allow_free_typing` is false, at least one `accepted_answers` entry MUST be in `word_bank`.\n"
        "   - For `short_text_cloze`, numbered markers `[1]..[n]` in `text` MUST match `gaps` 1:1 consecutively.\n"
        "   - Every exercise MUST set `difficulty_band` to "
        f"`{band}` and have a unique `exercise_id` (`ex-1`..`ex-{request.exercise_count}`).\n"
        "7. OUTPUT FORMAT & EXACT FIELD SCHEMA: Return ONLY a valid JSON object with keys:\n"
        "   `pack_title` (string), `estimated_minutes` (int 3-20), `exercises` (array).\n"
        "   EVERY exercise object MUST include these required base fields:\n"
        "   - `exercise_id` (string), `archetype` (one of allowed_archetypes), "
        "`curriculum_item_code` (exact code from weekly_items or srs_review_items), "
        f"`difficulty_band` ('{band}'), `prompt` (string), `hint` (string), "
        "`explanation` (concise pedagogical explanation of WHY the answer is correct, REQUIRED), "
        "`instruction_es` (optional brief Spanish guide for lower levels, string or null), "
        "`positive_feedback` (warm encouraging string, REQUIRED), `audio_text` (string or null).\n"
        "   PLUS exact archetype-specific required fields:\n"
        "   - `multiple_choice`: `options` (array of 4 unique strings), `correct_option_index` (int 0..3).\n"
        "   - `dialogue_response`: `speaker_name` (string), `speaker_line` (string), "
        "`options` (array of 4 unique strings), `correct_option_index` (int 0..3).\n"
        "   - `fill_blank_bank`: `sentence_template` (string containing '___'), "
        "`word_bank` (array of 2-6 strings), `accepted_answers` (non-empty array of strings), "
        "`allow_free_typing` (boolean).\n"
        "   - `word_unscramble`: `scrambled_tokens` (array of 3-12 strings), "
        "`accepted_sentences` (non-empty array of strings using exact scrambled_tokens words).\n"
        "   - `bucket_sort`: `bucket_a_label` (string), `bucket_b_label` (string), "
        "`items` (array of 3-8 objects `{text: string, correct_bucket: 'A' | 'B'}` — "
        "`correct_bucket` MUST be literally 'A' or 'B').\n"
        "   - `short_text_cloze`: `text` (string with markers [1], [2]...), "
        "`gaps` (array of `{gap_number: int, options: array of strings or null, "
        "accepted_answers: non-empty array of strings, max_words: int 1..3}`).\n"
        "   - `phonics_sound_match`: `target_phoneme` (string), `audio_asset_key` (string), "
        "`options` (array of 4 unique strings), `correct_option_index` (int 0..3).\n"
        f"{language_scaffolding_rule}"
        f"{anti_inertia_rule}"
        "   Do NOT include markdown fences or commentary outside the JSON object."
    )


def build_homework_user_prompt(
    request: HomeworkGenerationRequest,
    sanitized_teacher_notes: str | None,
    sanitized_previous_prompts: list[str],
    retry_feedback: list[str] | None = None,
) -> str:
    """Assemble the strictly scoped syllabus user prompt (zero PII)."""
    profile = request.profile
    band = request.difficulty_band

    weekly_payload = [
        _format_item_context(item, band) for item in request.weekly_items
    ]
    srs_payload = [
        _format_item_context(item, band) for item in request.srs_review_items
    ]

    sections: list[str] = [
        f"## PROFILE\n"
        f"- Code: {profile.code}\n"
        f"- Name: {profile.name}\n"
        f"- Age Range: {profile.age_min}-{profile.age_max}\n"
        f"- CEFR Level: {profile.cefr_level}\n"
        f"- Target Session Minutes: {profile.session_minutes_target}\n"
        f"- Tone Guidelines: {profile.tone_guidelines or 'Warm, encouraging British English.'}",
        f"## GENERATION TARGET\n"
        f"- Difficulty Band: {band}\n"
        f"- Exact Exercise Count: {request.exercise_count}\n"
        f"{_compute_mix_instructions(request)}",
        f"## WEEKLY ITEMS (ALLOWED SYLLABUS FOCUS)\n{json.dumps(weekly_payload, ensure_ascii=False, indent=2)}",
    ]

    if srs_payload:
        sections.append(
            f"## SRS REVIEW / RECYCLED ITEMS\n{json.dumps(srs_payload, ensure_ascii=False, indent=2)}"
        )

    if sanitized_teacher_notes:
        sections.append(
            f"## TEACHER WEEKLY FOCUS NOTES (ANONYMIZED)\n{sanitized_teacher_notes}"
        )

    if sanitized_previous_prompts:
        sections.append(
            "## PREVIOUS PROMPTS TO AVOID (DO NOT REPEAT OR CLOSELY COPY)\n"
            + "\n".join(f"- {prompt}" for prompt in sanitized_previous_prompts)
        )

    if retry_feedback:
        sections.append(
            "## CORRECTION FEEDBACK FROM PREVIOUS ATTEMPT (MUST FIX ALL ITEMS)\n"
            + "\n".join(f"- {err}" for err in retry_feedback)
        )

    return "\n\n".join(sections)
