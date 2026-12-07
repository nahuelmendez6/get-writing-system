"""Integration tests for POST /internal/homework/generate (HW-AI-02)."""

import logging
import time
from typing import Any

import pytest
from httpx import AsyncClient

from app.core.config import settings
from app.graphs.homework_generator import PROMPT_VERSION
from app.graphs.homework_generator import nodes as hw_nodes


def _valid_homework_payload(
    *,
    pack_type: str = "daily",
    difficulty_band: str = "core",
    exercise_count: int = 7,
    teacher_notes: str | None = None,
) -> dict[str, Any]:
    return {
        "profile": {
            "code": "GET_3",
            "name": "GET 3 (Team Up Now 3 + Cambridge A1 Movers Bridging)",
            "age_min": 8,
            "age_max": 10,
            "cefr_level": "A1+",
            "session_minutes_target": 10,
            "allowed_archetypes": [
                "multiple_choice",
                "dialogue_response",
                "fill_blank_bank",
                "word_unscramble",
                "bucket_sort",
                "short_text_cloze",
            ],
            "band_defaults": {
                "support": {"max_options": 3, "allow_free_typing": False},
                "core": {"max_options": 3, "allow_free_typing": False},
                "plus": {"max_options": 4, "allow_free_typing": True},
            },
            "tone_guidelines": "Use warm, encouraging British English.",
        },
        "pack_type": pack_type,
        "difficulty_band": difficulty_band,
        "weekly_items": [
            {
                "code": "GET3-U4-GRAM-MODALS",
                "title": "Obligation and prohibition (have to, mustn't, don't have to)",
                "item_type": "grammar",
                "target_content": {
                    "vocabulary": ["uniform", "helmet", "library"],
                    "structures": ["You mustn't run in the library."],
                },
                "common_traps": [
                    "Confusing mustn't with don't have to."
                ],
                "scaffolding_rules": {
                    "support": "Visible word bank with hints.",
                    "core": "Standard practice.",
                    "plus": "Contrastive reasoning.",
                },
                "few_shot_examples": [],
                "recycles_item_codes": ["GET3-U1-VOCAB-SUBJECTS"],
            },
            {
                "code": "GET3-BM1-SHOP-TALK",
                "title": "Shop Talk: requests and offers",
                "item_type": "bridging",
                "target_content": {
                    "vocabulary": ["biscuits", "sweets", "crisps"],
                    "structures": ["Would you like a bag?"],
                },
                "common_traps": [],
                "scaffolding_rules": {
                    "support": "3 clear dialogue options.",
                    "core": "Standard Movers Part 2.",
                    "plus": "Extended polite requests.",
                },
                "few_shot_examples": [],
                "recycles_item_codes": [],
            },
        ],
        "srs_review_items": [
            {
                "code": "GET3-U1-VOCAB-SUBJECTS",
                "title": "School subjects and days of the week",
                "item_type": "vocabulary",
                "target_content": {
                    "vocabulary": ["Maths", "Science", "Wednesday"],
                    "structures": ["I have Maths on Monday."],
                },
                "common_traps": ["Using 'in Monday' instead of 'on Monday'."],
                "scaffolding_rules": {
                    "support": "Word bank of 3 items.",
                    "core": "Standard gap fill.",
                    "plus": "Full timetable questions.",
                },
                "few_shot_examples": [],
                "recycles_item_codes": [],
            }
        ],
        "teacher_notes": teacher_notes,
        "previous_prompts_to_avoid": [
            "Complete the sentence about Wednesday.",
        ],
        "exercise_count": exercise_count,
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "endpoint",
    [
        "/internal/homework/generate",
        "/internal/v1/homework/generate",
    ],
)
async def test_generate_homework_endpoint_happy_path_under_12s(
    async_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    endpoint: str,
) -> None:
    """Both canonical and v1 internal homework endpoints return valid packs in < 12s."""
    monkeypatch.setattr(settings, "INTERNAL_API_KEY", "super-secret-internal-key")

    start = time.perf_counter()
    response = await async_client.post(
        endpoint,
        json=_valid_homework_payload(),
        headers={"X-Internal-API-Key": "super-secret-internal-key"},
    )
    elapsed = time.perf_counter() - start

    assert response.status_code == 200
    assert elapsed < 12.0
    data = response.json()
    assert data["prompt_version"] == PROMPT_VERSION
    assert data["model_used"] == "mock"
    assert len(data["exercises"]) == 7
    assert "token_usage" in data
    assert data["token_usage"]["input_tokens"] > 0
    assert data["token_usage"]["output_tokens"] > 0
    assert data["token_usage"]["estimated_cost_eur"] >= 0.0


@pytest.mark.asyncio
async def test_internal_auth_rejects_missing_and_invalid_keys(
    async_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Inter-service auth returns 401 when missing, 403 when wrong, 200 with Bearer or X-Internal-API-Key."""
    monkeypatch.setattr(settings, "INTERNAL_API_KEY", "expected-service-secret")
    payload = _valid_homework_payload(exercise_count=4)

    # 1. Missing credential -> 401
    resp_missing = await async_client.post("/internal/homework/generate", json=payload)
    assert resp_missing.status_code == 401
    assert resp_missing.json()["detail"]["error_code"] == "INTERNAL_AUTH_REQUIRED"

    # 2. Wrong credential -> 403
    resp_wrong = await async_client.post(
        "/internal/homework/generate",
        json=payload,
        headers={"X-Internal-API-Key": "wrong-key"},
    )
    assert resp_wrong.status_code == 403
    assert resp_wrong.json()["detail"]["error_code"] == "INTERNAL_AUTH_INVALID"

    # 3. Valid Bearer fallback -> 200
    resp_bearer = await async_client.post(
        "/internal/homework/generate",
        json=payload,
        headers={"Authorization": "Bearer expected-service-secret"},
    )
    assert resp_bearer.status_code == 200


@pytest.mark.asyncio
async def test_internal_auth_fails_closed_in_production_when_unset(
    async_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Production refuses unauthenticated calls if INTERNAL_API_KEY is unset."""
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "INTERNAL_API_KEY", None)

    resp = await async_client.post(
        "/internal/homework/generate",
        json=_valid_homework_payload(exercise_count=4),
    )
    assert resp.status_code == 401
    assert resp.json()["detail"]["error_code"] == "INTERNAL_AUTH_NOT_CONFIGURED"


@pytest.mark.asyncio
async def test_zero_pii_in_logs_when_teacher_notes_contain_pii(
    async_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """PII accidentally placed in teacher_notes never appears in logs or generated exercises."""
    monkeypatch.setattr(settings, "INTERNAL_API_KEY", "secret-key")
    pii_email = "minor.student@family-domain.es"
    pii_phone = "+34 699 888 777"
    pii_name = "Mateo Garcia"

    with caplog.at_level(logging.DEBUG):
        response = await async_client.post(
            "/internal/homework/generate",
            json=_valid_homework_payload(
                exercise_count=5,
                teacher_notes=f"My name is {pii_name}, email {pii_email}, phone {pii_phone}.",
            ),
            headers={"X-Internal-API-Key": "secret-key"},
        )

    assert response.status_code == 200
    response_text = response.text
    assert pii_email not in response_text
    assert pii_phone not in response_text
    assert pii_name not in response_text

    log_blob = "\n".join(record.getMessage() for record in caplog.records)
    assert pii_email not in log_blob
    assert pii_phone not in log_blob
    assert pii_name not in log_blob


@pytest.mark.asyncio
async def test_extra_pii_field_in_request_returns_422(
    async_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """extra='forbid' on HomeworkGenerationRequest rejects injected student PII fields."""
    monkeypatch.setattr(settings, "INTERNAL_API_KEY", "secret-key")
    payload = _valid_homework_payload(exercise_count=4)
    payload["student_email"] = "student@example.com"

    response = await async_client.post(
        "/internal/homework/generate",
        json=payload,
        headers={"X-Internal-API-Key": "secret-key"},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["error_code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_exhausted_retries_returns_502_structured_error(
    async_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When LLM fails guardrails across all retries, endpoint returns HTTP 502 cleanly."""
    monkeypatch.setattr(settings, "INTERNAL_API_KEY", "secret-key")

    async def failing_llm(*args: Any, **kwargs: Any) -> tuple[dict[str, Any], str, int, int]:
        return {"broken": True}, "gpt-4o-mini", 100, 20

    monkeypatch.setattr(hw_nodes, "call_homework_llm", failing_llm)

    response = await async_client.post(
        "/internal/homework/generate",
        json=_valid_homework_payload(exercise_count=4),
        headers={"X-Internal-API-Key": "secret-key"},
    )
    assert response.status_code == 502
    body = response.json()["detail"]
    assert body["error_code"] == "HOMEWORK_GENERATION_FAILED"
    assert body["details"]["max_retries"] == 2
