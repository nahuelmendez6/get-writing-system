"""Unit tests for HW-AI-02 homework_generator_graph, nodes, guardrails, and retries."""

import copy
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.core.config import settings
from app.core.exceptions import HomeworkGenerationError
from app.core.token_counter import TokenCounter
from app.graphs.homework_generator import (
    MAX_RETRIES,
    PROMPT_VERSION,
    homework_generator_graph,
    run_homework_generator_pipeline,
)
from app.graphs.homework_generator import nodes as hw_nodes
from app.graphs.homework_generator.guardrails import (
    get_age_length_limits,
    validate_deterministic_rules,
    validate_pedagogical_guardrails,
)
from app.graphs.homework_generator.mock_generator import generate_mock_homework_pack
from app.graphs.homework_generator.nodes import (
    prepare_syllabus_context_node,
)
from app.schemas.homework import (
    HomeworkArchetype,
    HomeworkGenerationRequest,
    HomeworkPackOutput,
)

GET3_SEED_PATH = (
    Path(__file__).resolve().parents[3]
    / "backend"
    / "app"
    / "homework"
    / "seeds"
    / "get3_curriculum.json"
)


def _sample_profile(
    *,
    code: str = "GET_3",
    age_min: int = 8,
    age_max: int = 10,
    allowed_archetypes: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "code": code,
        "name": "GET 3 (Team Up Now 3 + Cambridge A1 Movers Bridging)",
        "age_min": age_min,
        "age_max": age_max,
        "cefr_level": "A1+",
        "session_minutes_target": 10,
        "allowed_archetypes": allowed_archetypes
        or [
            "multiple_choice",
            "dialogue_response",
            "fill_blank_bank",
            "word_unscramble",
            "bucket_sort",
            "short_text_cloze",
        ],
        "band_defaults": {
            "support": {
                "max_options": 3,
                "allow_free_typing": False,
                "provide_sentence_starters": True,
            },
            "core": {
                "max_options": 3,
                "allow_free_typing": False,
            },
            "plus": {
                "max_options": 4,
                "allow_free_typing": True,
            },
        },
        "tone_guidelines": "Use warm, encouraging British English for 8-10 year olds.",
    }


def _sample_weekly_items() -> list[dict[str, Any]]:
    return [
        {
            "code": "GET3-U4-GRAM-MODALS",
            "title": "Obligation and prohibition (have to, mustn't, don't have to)",
            "item_type": "grammar",
            "target_content": {
                "vocabulary": ["uniform", "helmet", "library", "rules"],
                "structures": [
                    "You mustn't run in the library.",
                    "You don't have to wear a uniform on Sunday.",
                ],
            },
            "common_traps": [
                "Confusing mustn't (not allowed) with don't have to (not necessary)."
            ],
            "scaffolding_rules": {
                "support": "Use a clear word bank and cue cards for Not Allowed vs Not Necessary.",
                "core": "Standard GET 3 gap-fill and bucket sorting.",
                "plus": "Contrast mustn't and don't have to with because-chains.",
            },
            "few_shot_examples": [
                {
                    "archetype": "bucket_sort",
                    "band": "core",
                    "prompt": "Sort each rule into Not Allowed or Not Necessary.",
                    "bucket_a_label": "Not Allowed (mustn't)",
                    "bucket_b_label": "Not Necessary (don't have to)",
                    "items": [
                        {"text": "shout in the library", "correct_bucket": "A"},
                        {"text": "wear a uniform on Sunday", "correct_bucket": "B"},
                        {"text": "touch hot ovens", "correct_bucket": "A"},
                    ],
                }
            ],
            "recycles_item_codes": ["GET3-U1-VOCAB-SUBJECTS"],
        },
        {
            "code": "GET3-BM1-SHOP-TALK",
            "title": "Shop Talk: requests, offers and British prices",
            "item_type": "bridging",
            "target_content": {
                "vocabulary": ["biscuits", "sweets", "crisps", "pounds"],
                "structures": [
                    "Would you like a bag?",
                    "Can I have some biscuits, please?",
                ],
            },
            "common_traps": [
                "Using American 'cookies' instead of British 'biscuits'."
            ],
            "scaffolding_rules": {
                "support": "Provide 3 clear dialogue choices.",
                "core": "Standard Movers Part 2 dialogue responses.",
                "plus": "Include polite follow-up offers and prices 100-1,000.",
            },
            "few_shot_examples": [
                {
                    "archetype": "dialogue_response",
                    "band": "core",
                    "prompt": "Choose the best reply to the shopkeeper.",
                    "speaker_name": "Shopkeeper",
                    "speaker_line": "Would you like a bag for your biscuits?",
                    "options": [
                        "Yes, please!",
                        "Yes, I like.",
                        "No, I haven't.",
                    ],
                    "correct_option_index": 0,
                }
            ],
            "recycles_item_codes": [],
        },
        {
            "code": "GET3-BM4-STORY-TIME",
            "title": "Story Time: past simple verbs and Movers Part 5",
            "item_type": "reading_writing",
            "target_content": {
                "vocabulary": ["river", "bridge", "forest", "coin"],
                "structures": [
                    "Marcus walked to the river.",
                    "He found a shiny coin.",
                ],
            },
            "common_traps": [
                "Writing more than 3 words in Movers Part 5 open gaps."
            ],
            "scaffolding_rules": {
                "support": "Use 3 multiple-choice options for each gap.",
                "core": "Use 3-option Part 4 gaps.",
                "plus": "Include Movers Part 5 open 1-3 word gaps.",
            },
            "few_shot_examples": [],
            "recycles_item_codes": ["GET3-U1-VOCAB-SUBJECTS"],
        },
    ]


def _sample_srs_items() -> list[dict[str, Any]]:
    return [
        {
            "code": "GET3-U1-VOCAB-SUBJECTS",
            "title": "School subjects and days of the week",
            "item_type": "vocabulary",
            "target_content": {
                "vocabulary": ["Maths", "Science", "Art", "P.E.", "Wednesday"],
                "structures": ["I have Maths on Monday."],
            },
            "common_traps": [
                "Using 'in Monday' instead of 'on Monday'.",
                "Using American 'Math' instead of British 'Maths'.",
            ],
            "scaffolding_rules": {
                "support": "Show a 3-word bank highlighting 'on + day'.",
                "core": "Standard school timetable gap-fill.",
                "plus": "Combine subjects, days, and preferences.",
            },
            "few_shot_examples": [
                {
                    "archetype": "fill_blank_bank",
                    "band": "support",
                    "prompt": "Complete the timetable sentence.",
                    "sentence_template": "I have P.E. ___ Wednesday.",
                    "word_bank": ["on", "in", "at"],
                    "accepted_answers": ["on"],
                    "allow_free_typing": False,
                }
            ],
            "recycles_item_codes": [],
        }
    ]


def _build_request(
    *,
    pack_type: str = "daily",
    difficulty_band: str = "core",
    exercise_count: int = 7,
    include_srs: bool = True,
    teacher_notes: str | None = None,
    previous_prompts_to_avoid: list[str] | None = None,
    profile_override: dict[str, Any] | None = None,
) -> HomeworkGenerationRequest:
    return HomeworkGenerationRequest.model_validate(
        {
            "profile": profile_override or _sample_profile(),
            "pack_type": pack_type,
            "difficulty_band": difficulty_band,
            "weekly_items": _sample_weekly_items(),
            "srs_review_items": _sample_srs_items() if include_srs else [],
            "teacher_notes": teacher_notes,
            "previous_prompts_to_avoid": previous_prompts_to_avoid or [],
            "exercise_count": exercise_count,
        }
    )


@pytest.mark.asyncio
async def test_node1_prepare_syllabus_context_sanitizes_pii_and_scopes_prompt() -> None:
    """Node 1 injects versioned prompt, active band scaffolding, and strips PII from notes."""
    request = _build_request(
        difficulty_band="support",
        teacher_notes=(
            "Focus on mustn't vs don't have to. "
            "My name is Lucas Perez, contact parent@example.com or +34 612 345 678."
        ),
        previous_prompts_to_avoid=[
            "Complete the timetable sentence.",
        ],
    )

    state_update = await prepare_syllabus_context_node(
        {"request": request.model_dump(mode="json")}
    )

    assert state_update["prompt_version"] == PROMPT_VERSION
    assert PROMPT_VERSION == "hw_gen_v1.1"
    assert "ENGLISH HINTS" in state_update["system_prompt"] or "BRITISH ENGLISH" in state_update["system_prompt"]
    assert "ANTI-INERTIA" in state_update["system_prompt"]
    assert state_update["sanitized_pii_count"] >= 2
    assert "parent@example.com" not in (state_update["sanitized_teacher_notes"] or "")
    assert "612 345 678" not in (state_update["sanitized_teacher_notes"] or "")
    assert "parent@example.com" not in state_update["assembled_prompt"]
    assert "Lucas Perez" not in state_update["assembled_prompt"]
    assert "BRITISH ENGLISH ONLY" in state_update["system_prompt"]
    assert "GET3-U4-GRAM-MODALS" in state_update["assembled_prompt"]
    assert "GET3-U1-VOCAB-SUBJECTS" in state_update["assembled_prompt"]
    # Support scaffolding rule is injected for the requested support band
    assert "cue cards" in state_update["assembled_prompt"]


@pytest.mark.asyncio
@pytest.mark.parametrize("band", ["support", "core", "plus"])
async def test_full_graph_daily_pack_70_30_mix_all_bands(band: str) -> None:
    """Daily pack mixes weekly focus (~70%) and SRS review (~30%) cleanly across all bands."""
    request = _build_request(
        pack_type="daily",
        difficulty_band=band,
        exercise_count=7,
        include_srs=True,
    )

    pack = await run_homework_generator_pipeline(request)

    assert isinstance(pack, HomeworkPackOutput)
    assert len(pack.exercises) == 7
    assert pack.prompt_version == PROMPT_VERSION
    assert pack.token_usage.input_tokens > 0
    assert pack.token_usage.output_tokens > 0
    assert pack.token_usage.total_tokens == (
        pack.token_usage.input_tokens + pack.token_usage.output_tokens
    )
    assert pack.token_usage.estimated_cost_eur >= 0.0

    weekly_codes = {item.code for item in request.weekly_items}
    srs_codes = {item.code for item in request.srs_review_items}
    allowed_archetypes = {a.value for a in request.profile.allowed_archetypes}

    weekly_count = sum(1 for ex in pack.exercises if ex.curriculum_item_code in weekly_codes)
    srs_count = sum(1 for ex in pack.exercises if ex.curriculum_item_code in srs_codes)

    assert weekly_count >= 4
    assert srs_count >= 1
    assert all(ex.difficulty_band == band for ex in pack.exercises)
    assert all(ex.archetype in allowed_archetypes for ex in pack.exercises)


@pytest.mark.asyncio
async def test_full_graph_friday_quiz_covers_all_weekly_items() -> None:
    """Friday Mini-Quiz covers all weekly_items with balanced distribution."""
    request = _build_request(
        pack_type="friday_quiz",
        difficulty_band="core",
        exercise_count=9,
        include_srs=True,
    )

    pack = await run_homework_generator_pipeline(request)

    assert len(pack.exercises) == 9
    weekly_codes = {item.code for item in request.weekly_items}
    covered = {ex.curriculum_item_code for ex in pack.exercises}
    assert weekly_codes.issubset(covered)
    # Balanced distribution: each of 3 weekly items appears 3 times in a 9-exercise quiz
    for code in weekly_codes:
        assert sum(1 for ex in pack.exercises if ex.curriculum_item_code == code) == 3


@pytest.mark.asyncio
async def test_full_graph_supports_get1_phonics_sound_match() -> None:
    """Profile allowing phonics_sound_match (GET 1-2) passes age length and archetype rules."""
    profile = _sample_profile(
        code="GET_1",
        age_min=6,
        age_max=7,
        allowed_archetypes=["phonics_sound_match", "multiple_choice"],
    )
    request = HomeworkGenerationRequest.model_validate(
        {
            "profile": profile,
            "pack_type": "daily",
            "difficulty_band": "support",
            "weekly_items": [
                {
                    "code": "GET1-PHONICS-SH",
                    "title": "Jolly Phonics /ʃ/ sound",
                    "item_type": "phonics",
                    "target_content": {"vocabulary": ["ship", "shop", "fish"]},
                    "common_traps": [],
                    "scaffolding_rules": {"support": "Use clear audio cue."},
                    "few_shot_examples": [],
                    "recycles_item_codes": [],
                }
            ],
            "srs_review_items": [],
            "exercise_count": 4,
        }
    )

    pack = await run_homework_generator_pipeline(request)

    assert len(pack.exercises) == 4
    assert any(ex.archetype == HomeworkArchetype.PHONICS_SOUND_MATCH.value for ex in pack.exercises)
    max_prompt_len, _ = get_age_length_limits(7)
    assert all(len(ex.prompt) <= max_prompt_len for ex in pack.exercises)


def test_deterministic_validator_rejects_syllabus_archetype_duplicate_and_length() -> None:
    """Node 3 catches unknown curriculum codes, disallowed archetypes, duplicates, and age length."""
    request = _build_request(
        pack_type="daily",
        difficulty_band="core",
        exercise_count=4,
        include_srs=True,
        previous_prompts_to_avoid=["Repeated question from yesterday."],
    )
    draft = generate_mock_homework_pack(request, [])

    # Inject multiple deterministic violations
    draft["exercises"][0]["curriculum_item_code"] = "GET3-INVENTED-CODE"
    draft["exercises"][1]["prompt"] = "Repeated question from yesterday."
    draft["exercises"][2]["prompt"] = "A" * 260  # exceeds age_max=10 limit (240)
    draft["exercises"][3] = {
        "exercise_id": "ex-4",
        "curriculum_item_code": "GET3-U4-GRAM-MODALS",
        "difficulty_band": "core",
        "prompt": "Listen to the sound.",
        "hint": "Listen carefully to the first letters.",
        "positive_feedback": "Well done!",
        "audio_text": None,
        "archetype": "phonics_sound_match",  # not in GET_3 allowed_archetypes
        "target_phoneme": "/ʃ/",
        "audio_asset_key": "phonics/en-gb/sh.mp3",
        "options": ["ship", "cat", "dog"],
        "correct_option_index": 0,
    }

    _, errors = validate_deterministic_rules(
        draft, request, ["Repeated question from yesterday."]
    )

    joined = "\n".join(errors)
    assert "GET3-INVENTED-CODE" in joined
    assert "previous_prompts_to_avoid" in joined
    assert "exceeds age-appropriate limit" in joined
    assert "phonics_sound_match" in joined


def test_deterministic_validator_rejects_pii_leakage_in_output() -> None:
    """Node 3 blocks hard PII (email/phone) if an LLM accidentally emits it."""
    request = _build_request(exercise_count=4, include_srs=True)
    draft = generate_mock_homework_pack(request, [])
    draft["exercises"][0]["prompt"] = "Send your answer to child@example.com now."

    _, errors = validate_deterministic_rules(draft, request, [])
    assert any("PII leakage detected" in err for err in errors)


def test_pedagogical_guardrail_catches_mustnt_vs_dont_have_to_and_british_english() -> None:
    """Node 4 rejects mustn't/don't have to confusion, Americanisms, band leaks, and unsafe text."""
    request = _build_request(difficulty_band="support", exercise_count=4, include_srs=True)
    draft = generate_mock_homework_pack(request, [])

    # 1. Prohibition paired with don't have to (trap violation)
    draft["exercises"][0] = {
        "exercise_id": "ex-1",
        "curriculum_item_code": "GET3-U4-GRAM-MODALS",
        "difficulty_band": "support",
        "prompt": "It is not allowed to run in the library. You ___ run here.",
        "hint": "This is a rule for the support band.",
        "positive_feedback": "Not terrible, keep trying.",
        "audio_text": None,
        "archetype": "multiple_choice",
        "options": ["don't have to", "mustn't", "have to"],
        "correct_option_index": 0,
    }
    # 2. Americanism ("favorite" + "math") & free_typing in support band
    draft["exercises"][1] = {
        "exercise_id": "ex-2",
        "curriculum_item_code": "GET3-U1-VOCAB-SUBJECTS",
        "difficulty_band": "support",
        "prompt": "What is your favorite subject? Is it math?",
        "hint": "Check the timetable.",
        "positive_feedback": "Well done!",
        "audio_text": None,
        "archetype": "fill_blank_bank",
        "sentence_template": "I have P.E. ___.",
        "word_bank": ["in Monday", "on Monday"],
        "accepted_answers": ["in Monday"],
        "allow_free_typing": True,
    }
    # 3. Bucket sort conflating mustn't with not necessary
    draft["exercises"][2] = {
        "exercise_id": "ex-3",
        "curriculum_item_code": "GET3-U4-GRAM-MODALS",
        "difficulty_band": "support",
        "prompt": "Chat with me and sort these cards!",
        "hint": "Pick the right box.",
        "positive_feedback": "Super effort!",
        "audio_text": None,
        "archetype": "bucket_sort",
        "bucket_a_label": "Not Necessary (mustn't)",
        "bucket_b_label": "Not Allowed (don't have to)",
        "items": [
            {"text": "touch fire", "correct_bucket": "A"},
            {"text": "bring a toy", "correct_bucket": "B"},
            {"text": "shout loudly", "correct_bucket": "A"},
        ],
    }

    pack = HomeworkPackOutput.model_validate(draft)
    errors = validate_pedagogical_guardrails(pack, request)
    joined = "\n".join(errors)

    assert "mustn't" in joined and "don't have to" in joined
    assert "Internal learning band label leaked" in joined
    assert "discouraging tone" in joined
    assert "British English violation" in joined
    assert "allow_free_typing=False" in joined
    assert "use 'on' + day" in joined
    assert "Zero-free-chat" in joined
    assert "conflates lack of obligation" in joined


def test_pedagogical_guardrail_enforces_band_differentiation_for_cloze_and_options() -> None:
    """Support rejects open cloze gaps & 4 options; Plus accepts them."""
    cloze_ex = {
        "exercise_id": "ex-1",
        "curriculum_item_code": "GET3-BM4-STORY-TIME",
        "difficulty_band": "support",
        "prompt": "Read the story and fill in the gap.",
        "hint": "Use one to three words.",
        "positive_feedback": "Brilliant!",
        "audio_text": None,
        "archetype": "short_text_cloze",
        "text": "Marcus walked to the [1] in the morning.",
        "gaps": [
            {
                "gap_number": 1,
                "options": None,
                "accepted_answers": ["big river"],
                "max_words": 3,
            }
        ],
    }

    req_support = _build_request(difficulty_band="support", exercise_count=1, include_srs=False)
    pack_support = HomeworkPackOutput.model_validate(
        {
            "pack_title": "GET 3 Practice",
            "estimated_minutes": 5,
            "exercises": [cloze_ex],
            "model_used": "mock",
            "prompt_version": PROMPT_VERSION,
            "token_usage": {
                "input_tokens": 10,
                "output_tokens": 10,
                "total_tokens": 20,
                "estimated_cost_eur": 0.0,
                "estimated_cost_usd": 0.0,
            },
        }
    )
    support_errors = validate_pedagogical_guardrails(pack_support, req_support)
    assert any("support" in err and "short_text_cloze" in err for err in support_errors)

    req_plus = _build_request(difficulty_band="plus", exercise_count=1, include_srs=False)
    plus_ex = copy.deepcopy(cloze_ex)
    plus_ex["difficulty_band"] = "plus"
    pack_plus = HomeworkPackOutput.model_validate(
        {
            "pack_title": "GET 3 Practice",
            "estimated_minutes": 5,
            "exercises": [plus_ex],
            "model_used": "mock",
            "prompt_version": PROMPT_VERSION,
            "token_usage": {
                "input_tokens": 10,
                "output_tokens": 10,
                "total_tokens": 20,
                "estimated_cost_eur": 0.0,
                "estimated_cost_usd": 0.0,
            },
        }
    )
    assert validate_pedagogical_guardrails(pack_plus, req_plus) == []


@pytest.mark.asyncio
async def test_graph_retry_loop_recovers_after_deterministic_and_guardrail_failures(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Graph feeds validation errors back to generate_pack and recovers within MAX_RETRIES."""
    request = _build_request(difficulty_band="core", exercise_count=4, include_srs=True)
    valid_draft = generate_mock_homework_pack(request, [])

    bad_deterministic = copy.deepcopy(valid_draft)
    bad_deterministic["exercises"][0]["curriculum_item_code"] = "UNKNOWN-CODE"

    bad_guardrail = copy.deepcopy(valid_draft)
    bad_guardrail["exercises"][0]["prompt"] = "What is your favorite candy?"

    calls: list[str] = []

    async def fake_llm(
        system_prompt: str,
        user_prompt: str,
        request: HomeworkGenerationRequest,
        sanitized_previous_prompts: list[str],
    ) -> tuple[dict[str, Any], str, int, int]:
        calls.append(user_prompt)
        attempt = len(calls)
        if attempt == 1:
            return bad_deterministic, "gpt-4o-mini", 400, 200
        if attempt == 2:
            assert "CORRECTION FEEDBACK FROM PREVIOUS ATTEMPT" in user_prompt
            assert "UNKNOWN-CODE" in user_prompt
            return bad_guardrail, "gpt-4o-mini", 450, 220
        assert "British English violation" in user_prompt
        return valid_draft, "gpt-4o-mini", 500, 250

    monkeypatch.setattr(hw_nodes, "call_homework_llm", fake_llm)

    result = await run_homework_generator_pipeline(request)

    assert len(calls) == 3  # attempt 1 + 2 retries (MAX_RETRIES == 2)
    assert result.model_used == "gpt-4o-mini"
    assert result.prompt_version == PROMPT_VERSION
    # Tokens accumulated across all 3 attempts for BE-14 accuracy
    assert result.token_usage.input_tokens == 400 + 450 + 500
    assert result.token_usage.output_tokens == 200 + 220 + 250
    assert result.token_usage.total_tokens == 2020
    assert result.token_usage.estimated_cost_usd > 0.0
    assert result.token_usage.estimated_cost_eur == pytest.approx(
        TokenCounter.usd_to_eur(result.token_usage.estimated_cost_usd),
        abs=1e-5,
    )


@pytest.mark.asyncio
async def test_graph_exhausts_max_retries_and_raises_homework_generation_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """After MAX_RETRIES (2) failed retries (3 total attempts), raises HomeworkGenerationError."""
    request = _build_request(difficulty_band="core", exercise_count=4, include_srs=True)
    bad_draft = generate_mock_homework_pack(request, [])
    bad_draft["exercises"][0]["prompt"] = "Pick your favorite color in math class."

    attempt_count = 0

    async def always_bad_llm(
        system_prompt: str,
        user_prompt: str,
        request: HomeworkGenerationRequest,
        sanitized_previous_prompts: list[str],
    ) -> tuple[dict[str, Any], str, int, int]:
        nonlocal attempt_count
        attempt_count += 1
        return bad_draft, "gemini-3.5-flash", 300, 150

    monkeypatch.setattr(hw_nodes, "call_homework_llm", always_bad_llm)

    with pytest.raises(HomeworkGenerationError) as exc_info:
        await run_homework_generator_pipeline(request)

    assert attempt_count == MAX_RETRIES + 1  # 1 initial + 2 retries = 3
    assert exc_info.value.status_code == 502
    assert exc_info.value.error_code == "HOMEWORK_GENERATION_FAILED"
    assert exc_info.value.details["max_retries"] == 2
    assert len(exc_info.value.details["validation_errors"]) >= 1


@pytest.mark.asyncio
async def test_openai_provider_path_enforces_zdr_store_false_and_headers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """OpenAI call path injects ZDR headers and store=False into request payload."""
    request = _build_request(difficulty_band="core", exercise_count=3, include_srs=False)
    valid_pack = generate_mock_homework_pack(request, [])
    captured: dict[str, Any] = {}

    class DummyResponse:
        status_code = 200

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return {
                "choices": [{"message": {"content": json.dumps(valid_pack)}}],
                "usage": {"prompt_tokens": 321, "completion_tokens": 123},
            }

    class DummyAsyncClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        async def __aenter__(self) -> "DummyAsyncClient":
            return self

        async def __aexit__(self, *args: Any) -> None:
            return None

        async def post(
            self,
            url: str,
            headers: dict[str, str] | None = None,
            json: dict[str, Any] | None = None,
        ) -> DummyResponse:
            captured["url"] = url
            captured["headers"] = headers or {}
            captured["payload"] = json or {}
            return DummyResponse()

    monkeypatch.setattr(settings, "LLM_PROVIDER", "openai")
    monkeypatch.setattr(settings, "LLM_MODEL_NAME", "gpt-4o-mini")
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(httpx, "AsyncClient", DummyAsyncClient)

    result = await run_homework_generator_pipeline(request)

    assert captured["payload"]["store"] is False
    assert captured["headers"]["X-Zero-Data-Retention"] == "true"
    assert captured["headers"]["X-ZDR-Enforced"] == "true"
    assert result.token_usage.input_tokens == 321
    assert result.token_usage.output_tokens == 123
    assert result.token_usage.estimated_cost_eur > 0.0


@pytest.mark.asyncio
async def test_real_get3_curriculum_seed_generates_valid_packs() -> None:
    """End-to-end test using the real GET 3 curriculum seed from HW-DATA-01."""
    if not GET3_SEED_PATH.exists():
        pytest.skip("GET 3 seed file not present")

    seed = json.loads(GET3_SEED_PATH.read_text(encoding="utf-8"))
    profile = {
        key: seed["profile"][key]
        for key in (
            "code",
            "name",
            "age_min",
            "age_max",
            "cefr_level",
            "session_minutes_target",
            "allowed_archetypes",
            "band_defaults",
            "tone_guidelines",
        )
    }
    bm2_unit = next(u for u in seed["units"] if u["code"] == "GET3-BM2")
    u1_unit = next(u for u in seed["units"] if u["code"] == "GET3-U1")

    def _to_item(raw: dict[str, Any]) -> dict[str, Any]:
        return {
            "code": raw["code"],
            "title": raw["title"],
            "item_type": raw["item_type"],
            "target_content": raw["target_content"],
            "common_traps": raw["common_traps"],
            "scaffolding_rules": raw["scaffolding_rules"],
            "few_shot_examples": raw["few_shot_examples"],
            "recycles_item_codes": raw["recycles_item_codes"],
        }

    request = HomeworkGenerationRequest.model_validate(
        {
            "profile": profile,
            "pack_type": "daily",
            "difficulty_band": "core",
            "weekly_items": [_to_item(it) for it in bm2_unit["items"]],
            "srs_review_items": [_to_item(u1_unit["items"][0])],
            "exercise_count": 7,
        }
    )

    state = await homework_generator_graph.ainvoke(
        {"request": request.model_dump(mode="json")}
    )
    assert state["deterministic_passed"] is True
    assert state["guardrail_passed"] is True
    pack = HomeworkPackOutput.model_validate(state["final_output"])
    assert len(pack.exercises) == 7
    assert pack.prompt_version == PROMPT_VERSION


@pytest.mark.asyncio
async def test_gemini_provider_path_enforces_zdr_headers_and_parses_usage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Gemini call path sends ZDR headers, strips store_logs wire key, and records usageMetadata."""
    request = _build_request(difficulty_band="core", exercise_count=3, include_srs=False)
    valid_pack = generate_mock_homework_pack(request, [])
    captured: dict[str, Any] = {}

    class DummyResponse:
        status_code = 200

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return {
                "candidates": [
                    {"content": {"parts": [{"text": json.dumps(valid_pack)}]}}
                ],
                "usageMetadata": {
                    "promptTokenCount": 512,
                    "candidatesTokenCount": 256,
                },
            }

    class DummyAsyncClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        async def __aenter__(self) -> "DummyAsyncClient":
            return self

        async def __aexit__(self, *args: Any) -> None:
            return None

        async def post(
            self,
            url: str,
            headers: dict[str, str] | None = None,
            json: dict[str, Any] | None = None,
        ) -> DummyResponse:
            captured["url"] = url
            captured["headers"] = headers or {}
            captured["payload"] = json or {}
            return DummyResponse()

    monkeypatch.setattr(settings, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(settings, "LLM_MODEL_NAME", "gemini-3.5-flash")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setattr(httpx, "AsyncClient", DummyAsyncClient)

    result = await run_homework_generator_pipeline(request)

    assert "generativelanguage.googleapis.com" in captured["url"]
    assert captured["headers"]["X-Zero-Data-Retention"] == "true"
    assert captured["headers"]["X-Goog-Data-Governance"] == "no-training"
    assert "store_logs" not in captured["payload"]
    assert result.model_used == "gemini-3.5-flash"
    assert result.token_usage.input_tokens == 512
    assert result.token_usage.output_tokens == 256
    assert result.token_usage.estimated_cost_eur > 0.0


def test_pedagogical_guardrail_blocks_unsafe_child_content_and_core_free_typing() -> None:
    """Node 4 blocks unsafe vocabulary for minors and core-band free typing."""
    request = _build_request(difficulty_band="core", exercise_count=2, include_srs=False)
    draft = generate_mock_homework_pack(request, [])
    draft["exercises"][0] = {
        "exercise_id": "ex-1",
        "curriculum_item_code": "GET3-U4-GRAM-MODALS",
        "difficulty_band": "core",
        "prompt": "Choose the right word about vodka at school.",
        "hint": "Look carefully at the sentence.",
        "positive_feedback": "Well done!",
        "audio_text": None,
        "archetype": "multiple_choice",
        "options": ["mustn't", "have to", "can"],
        "correct_option_index": 0,
    }
    draft["exercises"][1] = {
        "exercise_id": "ex-2",
        "curriculum_item_code": "GET3-BM1-SHOP-TALK",
        "difficulty_band": "core",
        "prompt": "Complete the shop sentence.",
        "hint": "Check the word bank.",
        "positive_feedback": "Great effort!",
        "audio_text": None,
        "archetype": "fill_blank_bank",
        "sentence_template": "Can I have some ___, please?",
        "word_bank": ["biscuits", "sweets"],
        "accepted_answers": ["biscuits"],
        "allow_free_typing": True,
    }

    pack = HomeworkPackOutput.model_validate(draft)
    errors = validate_pedagogical_guardrails(pack, request)
    joined = "\n".join(errors)
    assert "Child safety violation (substances)" in joined
    assert "'core' band fill_blank_bank must set allow_free_typing=False" in joined
