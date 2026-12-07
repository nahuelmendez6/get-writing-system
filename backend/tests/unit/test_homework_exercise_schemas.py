"""Backend tests for HW-AI-01 closed-archetype contracts and GET 3 compatibility."""

import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.homework.schemas import (
    ExerciseUnionAdapter,
    HomeworkArchetype,
    HomeworkGenerationRequest,
    HomeworkPackOutput,
    HomeworkProfileContext,
    HomeworkTokenUsage,
)

GET3_SEED_PATH = (
    Path(__file__).resolve().parents[2]
    / "app"
    / "homework"
    / "seeds"
    / "get3_curriculum.json"
)
AI_SERVICE_HOMEWORK_SCHEMA_PATH = (
    Path(__file__).resolve().parents[3]
    / "ai_service"
    / "app"
    / "schemas"
    / "homework.py"
)


def test_all_get3_seed_few_shot_examples_conform_to_exercise_union() -> None:
    """Single-blank GET 3 few_shot_examples validate; multi-blank fill_blank fails."""
    raw = json.loads(GET3_SEED_PATH.read_text(encoding="utf-8"))
    validated_count = 0
    multi_blank_rejected = 0

    for unit in raw["units"]:
        for item in unit["items"]:
            for idx, example in enumerate(item["few_shot_examples"], start=1):
                payload: dict[str, Any] = {
                    k: v for k, v in example.items() if k != "band"
                }
                payload.setdefault("exercise_id", f"{item['code']}-ex-{idx}")
                payload.setdefault("curriculum_item_code", item["code"])
                payload.setdefault("difficulty_band", example.get("band", "core"))
                payload.setdefault(
                    "hint", "Look closely at the clues in the sentence!"
                )
                payload.setdefault("positive_feedback", "Well done!")

                is_multi_blank_fill = (
                    payload.get("archetype") == "fill_blank_bank"
                    and str(payload.get("sentence_template", "")).count("___") > 1
                )
                if is_multi_blank_fill:
                    with pytest.raises(ValidationError):
                        ExerciseUnionAdapter.validate_python(payload)
                    multi_blank_rejected += 1
                    continue

                parsed = ExerciseUnionAdapter.validate_python(payload)
                assert parsed.curriculum_item_code == item["code"]
                validated_count += 1

    assert validated_count >= 50
    assert multi_blank_rejected == 2


def test_backend_and_ai_service_json_schemas_are_in_exact_parity() -> None:
    """Verify decoupled backend schemas match ai_service schemas 1:1."""
    spec = importlib.util.spec_from_file_location(
        "ai_service_homework_schemas_ref",
        AI_SERVICE_HOMEWORK_SCHEMA_PATH,
    )
    assert spec is not None and spec.loader is not None
    ai_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ai_module)

    assert (
        HomeworkGenerationRequest.model_json_schema()
        == ai_module.HomeworkGenerationRequest.model_json_schema()
    )
    assert (
        HomeworkPackOutput.model_json_schema()
        == ai_module.HomeworkPackOutput.model_json_schema()
    )


def test_backend_schemas_reject_free_chat_and_pii_injection() -> None:
    """Backend contracts enforce closed archetypes and zero PII in requests."""
    with pytest.raises(ValidationError):
        ExerciseUnionAdapter.validate_python(
            {
                "exercise_id": "bad-1",
                "curriculum_item_code": "GET3-U1-VOC-01",
                "difficulty_band": "core",
                "prompt": "Tell me anything you want.",
                "hint": "Write freely.",
                "positive_feedback": "Nice!",
                "archetype": "free_chat",
            }
        )

    with pytest.raises(ValidationError):
        HomeworkGenerationRequest.model_validate(
            {
                "profile": HomeworkProfileContext(
                    code="GET_3",
                    name="GET 3",
                    age_min=8,
                    age_max=10,
                    cefr_level="A1+",
                    allowed_archetypes=[HomeworkArchetype.MULTIPLE_CHOICE],
                ).model_dump(),
                "pack_type": "daily",
                "difficulty_band": "core",
                "weekly_items": [
                    {
                        "code": "GET3-U1-VOC-01",
                        "title": "Subjects",
                        "item_type": "vocabulary",
                    }
                ],
                "exercise_count": 7,
                "student_full_name": "Minor PII",
            }
        )

    usage = HomeworkTokenUsage(
        input_tokens=400,
        output_tokens=200,
        total_tokens=600,
        estimated_cost_eur=0.0008,
    )
    assert usage.total_tokens == 600
