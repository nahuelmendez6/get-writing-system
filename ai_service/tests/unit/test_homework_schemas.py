"""Unit tests for HW-AI-01 closed-archetype Pydantic contracts in ai_service."""

from typing import Any

import pytest
from pydantic import ValidationError

from app.schemas.homework import (
    BucketSortExercise,
    BucketSortItem,
    ClozeGap,
    CurriculumItemPromptContext,
    DialogueResponseExercise,
    ExerciseUnionAdapter,
    FillBlankBankExercise,
    HomeworkArchetype,
    HomeworkGenerationRequest,
    HomeworkPackOutput,
    HomeworkProfileContext,
    HomeworkTokenUsage,
    MultipleChoiceExercise,
    PhonicsSoundMatchExercise,
    ShortTextClozeExercise,
    WordUnscrambleExercise,
)


def _base(
    exercise_id: str,
    item_code: str = "GET3-U4-GRM-01",
    band: str = "core",
) -> dict[str, Any]:
    return {
        "exercise_id": exercise_id,
        "curriculum_item_code": item_code,
        "difficulty_band": band,
        "prompt": "Read carefully and answer.",
        "hint": "Check the grammar rule we saw in class.",
        "positive_feedback": "Brilliant work!",
        "audio_text": None,
    }


def _all_seven_valid_exercises() -> list[dict[str, Any]]:
    return [
        {
            **_base("ex-1"),
            "archetype": "multiple_choice",
            "options": ["Science", "Music", "P.E."],
            "correct_option_index": 0,
        },
        {
            **_base("ex-2", "GET3-BM1-BRG-01"),
            "archetype": "dialogue_response",
            "speaker_name": "Shopkeeper",
            "speaker_line": "Would you like a bag?",
            "options": ["Yes, please!", "Yes, I like.", "No, I don't have."],
            "correct_option_index": 0,
        },
        {
            **_base("ex-3"),
            "archetype": "fill_blank_bank",
            "sentence_template": "You ___ run in the library.",
            "word_bank": ["mustn't", "don't have to", "has to"],
            "accepted_answers": ["mustn't", "must not"],
            "allow_free_typing": False,
        },
        {
            **_base("ex-4"),
            "archetype": "word_unscramble",
            "scrambled_tokens": ["never", "clean", "the kitchen.", "They"],
            "accepted_sentences": ["They never clean the kitchen."],
        },
        {
            **_base("ex-5"),
            "archetype": "bucket_sort",
            "bucket_a_label": "Not Allowed (mustn't)",
            "bucket_b_label": "Not Necessary (don't have to)",
            "items": [
                {"text": "touch hot ovens", "correct_bucket": "A"},
                {"text": "wear a uniform on Sunday", "correct_bucket": "B"},
                {"text": "shout in the library", "correct_bucket": "A"},
            ],
        },
        {
            **_base("ex-6", "GET3-BM4-RW-01", "plus"),
            "archetype": "short_text_cloze",
            "text": "Marcus walked to the river [1] breakfast and found a coin [2].",
            "gaps": [
                {
                    "gap_number": 1,
                    "options": ["before", "after", "under"],
                    "accepted_answers": ["before"],
                },
                {
                    "gap_number": 2,
                    "options": None,
                    "accepted_answers": ["near the wall", "by the wall"],
                    "max_words": 3,
                },
            ],
        },
        {
            **_base("ex-7", "GET1-PHONICS-SH", "support"),
            "archetype": "phonics_sound_match",
            "target_phoneme": "/ʃ/",
            "audio_asset_key": "phonics/en-gb/sh.mp3",
            "options": ["ship", "cat", "dog"],
            "correct_option_index": 0,
        },
    ]


def test_all_seven_closed_archetypes_validate_inside_pack_output() -> None:
    """All 7 closed archetypes parse cleanly through ExerciseUnion and HomeworkPackOutput."""
    exercises_raw = _all_seven_valid_exercises()
    parsed = [ExerciseUnionAdapter.validate_python(ex) for ex in exercises_raw]

    assert isinstance(parsed[0], MultipleChoiceExercise)
    assert isinstance(parsed[1], DialogueResponseExercise)
    assert isinstance(parsed[2], FillBlankBankExercise)
    assert isinstance(parsed[3], WordUnscrambleExercise)
    assert isinstance(parsed[4], BucketSortExercise)
    assert isinstance(parsed[5], ShortTextClozeExercise)
    assert isinstance(parsed[6], PhonicsSoundMatchExercise)

    pack = HomeworkPackOutput.model_validate(
        {
            "pack_title": "GET 3 — Daily Practice",
            "estimated_minutes": 8,
            "exercises": exercises_raw,
            "model_used": "gpt-4o-mini",
            "prompt_version": "hw_gen_v1.0",
            "token_usage": {
                "input_tokens": 1200,
                "output_tokens": 650,
                "total_tokens": 1850,
                "estimated_cost_eur": 0.0012,
                "estimated_cost_usd": 0.0013,
            },
        }
    )
    assert len(pack.exercises) == 7
    assert pack.token_usage.total_tokens == 1850


def test_free_chat_and_extra_fields_are_rejected() -> None:
    """Unknown archetypes (free_chat) and extra/PII fields are strictly rejected."""
    with pytest.raises(ValidationError):
        ExerciseUnionAdapter.validate_python(
            {
                **_base("ex-chat"),
                "archetype": "free_chat",
                "message": "Chat with me!",
            }
        )

    with pytest.raises(ValidationError):
        MultipleChoiceExercise.model_validate(
            {
                **_base("ex-extra"),
                "archetype": "multiple_choice",
                "options": ["A", "B"],
                "correct_option_index": 0,
                "student_name": "PII should fail",
            }
        )


def test_option_index_and_duplicate_option_validators() -> None:
    """Out-of-range indices, duplicate options, and option-count bounds fail."""
    # MultipleChoice index out of range
    with pytest.raises(ValidationError):
        MultipleChoiceExercise.model_validate(
            {
                **_base("ex-mc-oob"),
                "archetype": "multiple_choice",
                "options": ["A", "B"],
                "correct_option_index": 2,
            }
        )

    # Case-insensitive duplicate options
    with pytest.raises(ValidationError):
        MultipleChoiceExercise.model_validate(
            {
                **_base("ex-mc-dup"),
                "archetype": "multiple_choice",
                "options": ["Science", "science"],
                "correct_option_index": 0,
            }
        )

    # DialogueResponse accepts up to 4 options and rejects 5
    valid_dlg4 = DialogueResponseExercise.model_validate(
        {
            **_base("ex-dlg-4"),
            "archetype": "dialogue_response",
            "speaker_name": "Doctor",
            "speaker_line": "What's the matter?",
            "options": ["A", "B", "C", "D"],
            "correct_option_index": 0,
        }
    )
    assert len(valid_dlg4.options) == 4
    with pytest.raises(ValidationError):
        DialogueResponseExercise.model_validate(
            {
                **_base("ex-dlg-5"),
                "archetype": "dialogue_response",
                "speaker_name": "Doctor",
                "speaker_line": "What's the matter?",
                "options": ["A", "B", "C", "D", "E"],
                "correct_option_index": 0,
            }
        )

    # PhonicsSoundMatch index out of range
    with pytest.raises(ValidationError):
        PhonicsSoundMatchExercise.model_validate(
            {
                **_base("ex-ph-oob"),
                "archetype": "phonics_sound_match",
                "target_phoneme": "ch",
                "audio_asset_key": "phonics/ch.mp3",
                "options": ["chair", "bear"],
                "correct_option_index": 5,
            }
        )


def test_fill_blank_bank_validators() -> None:
    """FillBlankBank enforces ___ placeholder and bank-answer consistency."""
    # Missing ___ marker
    with pytest.raises(ValidationError):
        FillBlankBankExercise.model_validate(
            {
                **_base("ex-fb-1"),
                "archetype": "fill_blank_bank",
                "sentence_template": "I have P.E. on Wednesday.",
                "word_bank": ["on", "in"],
                "accepted_answers": ["on"],
                "allow_free_typing": False,
            }
        )

    # Answer missing from word_bank when allow_free_typing=False
    with pytest.raises(ValidationError):
        FillBlankBankExercise.model_validate(
            {
                **_base("ex-fb-2"),
                "archetype": "fill_blank_bank",
                "sentence_template": "I have P.E. ___ Wednesday.",
                "word_bank": ["in", "at"],
                "accepted_answers": ["on"],
                "allow_free_typing": False,
            }
        )

    # Plus band with allow_free_typing=True allows empty word_bank
    free_ex = FillBlankBankExercise.model_validate(
        {
            **_base("ex-fb-3", band="plus"),
            "archetype": "fill_blank_bank",
            "sentence_template": "She ___ got a headache.",
            "word_bank": [],
            "accepted_answers": ["has", "'s"],
            "allow_free_typing": True,
        }
    )
    assert free_ex.allow_free_typing is True


def test_word_unscramble_and_bucket_sort_validators() -> None:
    """WordUnscramble rejects invented words; BucketSort enforces 3-6 unique items."""
    # WordUnscramble invented word
    with pytest.raises(ValidationError):
        WordUnscrambleExercise.model_validate(
            {
                **_base("ex-wu-bad"),
                "archetype": "word_unscramble",
                "scrambled_tokens": ["play", "she", "Can", "chess?"],
                "accepted_sentences": ["Can she play football?"],
            }
        )

    # BucketSort fewer than 3 items
    with pytest.raises(ValidationError):
        BucketSortExercise.model_validate(
            {
                **_base("ex-bs-few"),
                "archetype": "bucket_sort",
                "bucket_a_label": "Sweet",
                "bucket_b_label": "Savoury",
                "items": [
                    BucketSortItem(text="cake", correct_bucket="A"),
                    BucketSortItem(text="cheese", correct_bucket="B"),
                ],
            }
        )

    # BucketSort identical labels
    with pytest.raises(ValidationError):
        BucketSortExercise.model_validate(
            {
                **_base("ex-bs-same"),
                "archetype": "bucket_sort",
                "bucket_a_label": "Countable",
                "bucket_b_label": "countable ",
                "items": [
                    {"text": "apple", "correct_bucket": "A"},
                    {"text": "milk", "correct_bucket": "B"},
                    {"text": "cheese", "correct_bucket": "B"},
                ],
            }
        )

    # BucketSort duplicate item text
    with pytest.raises(ValidationError):
        BucketSortExercise.model_validate(
            {
                **_base("ex-bs-dup"),
                "archetype": "bucket_sort",
                "bucket_a_label": "Countable",
                "bucket_b_label": "Uncountable",
                "items": [
                    {"text": "apple", "correct_bucket": "A"},
                    {"text": "Apple", "correct_bucket": "A"},
                    {"text": "milk", "correct_bucket": "B"},
                ],
            }
        )


def test_short_text_cloze_validators_part4_and_part5() -> None:
    """ShortTextCloze enforces exact [1]..[n] alignment, Part 4 options, and Part 5 1-3 words."""
    # Missing [2] marker in text
    with pytest.raises(ValidationError):
        ShortTextClozeExercise.model_validate(
            {
                **_base("ex-cl-1"),
                "archetype": "short_text_cloze",
                "text": "She goes to school [1] Monday.",
                "gaps": [
                    ClozeGap(gap_number=1, options=["on", "in"], accepted_answers=["on"]),
                    ClozeGap(gap_number=2, options=["at", "on"], accepted_answers=["at"]),
                ],
            }
        )

    # Non-consecutive markers [1] and [3]
    with pytest.raises(ValidationError):
        ShortTextClozeExercise.model_validate(
            {
                **_base("ex-cl-2"),
                "archetype": "short_text_cloze",
                "text": "One [1] and three [3].",
                "gaps": [
                    {"gap_number": 1, "options": ["a", "b"], "accepted_answers": ["a"]},
                    {"gap_number": 3, "options": ["c", "d"], "accepted_answers": ["c"]},
                ],
            }
        )

    # Part 4 accepted answer not in options
    with pytest.raises(ValidationError):
        ClozeGap(gap_number=1, options=["in", "at"], accepted_answers=["on"])

    # Part 5 open answer > 3 words rejected
    with pytest.raises(ValidationError):
        ClozeGap(
            gap_number=1,
            options=None,
            accepted_answers=["in the very old garden"],
            max_words=3,
        )


def test_generation_request_and_pack_output_guards() -> None:
    """HomeworkGenerationRequest enforces zero-PII & uniqueness; PackOutput enforces unique IDs."""
    profile = HomeworkProfileContext(
        code="GET_3",
        name="GET 3",
        age_min=8,
        age_max=10,
        cefr_level="A1+",
        allowed_archetypes=[
            HomeworkArchetype.MULTIPLE_CHOICE,
            HomeworkArchetype.DIALOGUE_RESPONSE,
        ],
    )
    item = CurriculumItemPromptContext(
        code="GET3-U2-VOC-01",
        title="Shops and prices",
        item_type="vocabulary",
    )

    req = HomeworkGenerationRequest(
        profile=profile,
        pack_type="daily",
        difficulty_band="core",
        weekly_items=[item],
        exercise_count=7,
    )
    assert req.pack_type == "daily"

    # Reject PII extra field in HomeworkGenerationRequest
    with pytest.raises(ValidationError):
        HomeworkGenerationRequest.model_validate(
            {
                **req.model_dump(),
                "student_email": "child@example.com",
            }
        )

    # Reject duplicate weekly_items codes
    with pytest.raises(ValidationError):
        HomeworkGenerationRequest(
            profile=profile,
            pack_type="daily",
            difficulty_band="core",
            weekly_items=[item, item],
            exercise_count=7,
        )

    # Reject inconsistent token totals
    with pytest.raises(ValidationError):
        HomeworkTokenUsage(
            input_tokens=500,
            output_tokens=300,
            total_tokens=700,
            estimated_cost_eur=0.001,
        )

    # Reject duplicate exercise_id in HomeworkPackOutput
    ex_a = _all_seven_valid_exercises()[0]
    ex_b = {**_all_seven_valid_exercises()[1], "exercise_id": ex_a["exercise_id"]}
    with pytest.raises(ValidationError):
        HomeworkPackOutput.model_validate(
            {
                "pack_title": "Duplicate ID Pack",
                "estimated_minutes": 6,
                "exercises": [ex_a, ex_b],
                "model_used": "mock",
                "prompt_version": "hw_gen_v1.0",
                "token_usage": {
                    "input_tokens": 100,
                    "output_tokens": 50,
                    "total_tokens": 150,
                    "estimated_cost_eur": 0.0,
                },
            }
        )
