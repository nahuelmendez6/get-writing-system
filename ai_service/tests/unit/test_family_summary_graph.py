"""Unit & API tests for HW-AI-03 family_summary_graph and /internal/homework/family-summary."""

from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from app.core.config import settings
from app.core.exceptions import HomeworkGenerationError
from app.graphs.family_summary import PROMPT_VERSION, run_family_summary_pipeline
from app.graphs.family_summary import nodes as family_nodes
from app.graphs.family_summary.guardrails import (
    MAX_TOTAL_WORDS,
    validate_family_summary,
)
from app.main import app
from app.schemas.homework import FamilySummaryOutput, FamilySummaryRequest


def _sample_request(**overrides: Any) -> FamilySummaryRequest:
    base: dict[str, Any] = {
        "student_first_name": "Lucas",
        "level_name": "GET 3",
        "week_label": "Semana del 5 al 9 de octubre",
        "days_practiced": 5,
        "total_minutes": 45,
        "current_streak": 5,
        "topics_covered": [
            "Jobs and Duties (have to / mustn't vs don't have to)",
            "Why and Because",
        ],
        "friday_quiz_score": 90.0,
        "mastered_topics": ["Jobs vocabulary", "Why and Because"],
        "review_topics": ["mustn't vs don't have to"],
        "common_traps_hit": ["Confundir mustn't con don't have to"],
        "language": "es",
    }
    base.update(overrides)
    return FamilySummaryRequest.model_validate(base)


def test_family_summary_request_privacy_validators() -> None:
    """FamilySummaryRequest must accept first name only and reject emails/surnames."""
    valid = _sample_request(student_first_name="  María José  ")
    assert valid.student_first_name == "María José"

    with pytest.raises(ValidationError):
        _sample_request(student_first_name="lucas@getidiomas.com")

    with pytest.raises(ValidationError):
        _sample_request(student_first_name="Lucas Garcia Fernandez")

    with pytest.raises(ValidationError):
        _sample_request(topics_covered=[])

    with pytest.raises(ValidationError):
        _sample_request(language="fr")


@pytest.mark.asyncio
async def test_family_summary_pipeline_extreme_zero_days_and_perfect_five_days(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify warm, factual Spanish summaries for 0 days, 1 day, and 5/5 perfect."""
    monkeypatch.setattr(settings, "LLM_PROVIDER", "mock")

    # 1. Extreme case: 0 days practiced and no Friday Mini-Quiz
    zero_req = _sample_request(
        student_first_name="Mia",
        days_practiced=0,
        total_minutes=0,
        current_streak=0,
        friday_quiz_score=None,
        mastered_topics=[],
        review_topics=["Shop Talk: peticiones educadas"],
        topics_covered=["Shop Talk: peticiones educadas"],
    )
    zero_out = await run_family_summary_pipeline(zero_req)
    assert zero_out.prompt_version == PROMPT_VERSION
    assert zero_out.token_usage.total_tokens > 0
    full_zero = " ".join(
        [
            zero_out.what_we_worked_on,
            zero_out.effort_and_consistency,
            zero_out.strengths_and_next_steps,
            zero_out.home_tip_2min,
        ]
    )
    assert len(full_zero.split()) <= MAX_TOTAL_WORDS
    assert "Mia" in full_zero
    assert "%" not in full_zero  # never invents a quiz score when None
    assert "no worries" in zero_out.effort_and_consistency.lower()

    # 2. 1 day practiced -> gentle encouragement without guilt
    one_req = _sample_request(
        student_first_name="Hugo",
        days_practiced=1,
        total_minutes=9,
        current_streak=1,
        friday_quiz_score=None,
        mastered_topics=[],
        review_topics=[],
    )
    one_out = await run_family_summary_pipeline(one_req)
    assert "1 day" in one_out.effort_and_consistency
    assert "%" not in one_out.strengths_and_next_steps

    # 3. 5/5 perfect week with Friday quiz & dinner mustn't/doesn't have to home tip
    perfect_req = _sample_request(days_practiced=5, friday_quiz_score=95.0)
    perfect_out = await run_family_summary_pipeline(perfect_req)
    assert "95%" in perfect_out.strengths_and_next_steps
    assert "5 days" in perfect_out.effort_and_consistency
    assert "mustn't" in perfect_out.home_tip_2min
    assert "don't have to" in perfect_out.home_tip_2min


def test_family_summary_guardrails_reject_band_leak_shaming_length_and_hallucination() -> (
    None
):
    """Guardrail must block band labels, guilt/shaming, >180 words, and fake scores."""
    req_no_quiz = _sample_request(days_practiced=0, total_minutes=0, friday_quiz_score=None)
    base_usage = {
        "input_tokens": 100,
        "output_tokens": 80,
        "total_tokens": 180,
        "estimated_cost_eur": 0.0001,
        "estimated_cost_usd": 0.0001,
    }

    bad_draft = {
        "what_we_worked_on": (
            "En GET 3 Lucas está en la banda support y trabajó esta semana con "
            "temas de inglés."
        ),
        "effort_and_consistency": (
            "Ha practicado 5 días toda la semana pero es un poco vago en casa."
        ),
        "strengths_and_next_steps": (
            "En el Mini-Quiz sacó un 95% excelente esta semana; contacto "
            "lucas@correo.com para dudas."
        ),
        "home_tip_2min": (
            "Durante dos minutos en la cena practicad frases cortas en inglés."
        ),
        "model_used": "mock",
        "prompt_version": PROMPT_VERSION,
        "token_usage": base_usage,
    }

    validated, errors = validate_family_summary(
        draft_summary=bad_draft,
        request=req_no_quiz,
    )
    assert validated is None
    joined = " | ".join(errors).lower()
    assert "learning_band" in joined
    assert "shaming" in joined
    assert "pii" in joined
    assert "friday_quiz_score is none" in joined
    assert "days_practiced is 0" in joined

    # Excess word count (> 180 words) rejected
    long_block = " ".join(["semana"] * 50)
    long_draft = {
        "what_we_worked_on": f"En esta {long_block}",
        "effort_and_consistency": f"Con calma {long_block}",
        "strengths_and_next_steps": f"Para la próxima {long_block}",
        "home_tip_2min": f"En casa {long_block}",
        "model_used": "mock",
        "prompt_version": PROMPT_VERSION,
        "token_usage": base_usage,
    }
    validated_long, long_errors = validate_family_summary(
        draft_summary=long_draft,
        request=_sample_request(),
    )
    assert validated_long is None
    assert any("mobile reading cap" in e.lower() for e in long_errors)


@pytest.mark.asyncio
async def test_family_summary_graph_retries_on_validation_error_and_exhausts_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Retry loop recovers on attempt 2 with feedback and raises 502 if exhausted."""
    req = _sample_request(friday_quiz_score=None)
    calls = {"count": 0}

    async def _recover_on_second_call(**_kwargs: Any) -> tuple[dict[str, Any], str, int, int]:
        calls["count"] += 1
        if calls["count"] == 1:
            return (
                {
                    "what_we_worked_on": "In GET 3 this week we worked on vocabulary.",
                    "effort_and_consistency": "Lucas has practised 5 days with great consistency.",
                    "strengths_and_next_steps": "In the Mini-Quiz he scored 100% across all topics.",
                    "home_tip_2min": "At dinner spend two minutes practising English together.",
                },
                "mock",
                120,
                90,
            )
        return (
            {
                "what_we_worked_on": "In GET 3 this week we practised homework and routines.",
                "effort_and_consistency": "Lucas has practised 5 days with brilliant consistency.",
                "strengths_and_next_steps": (
                    "He has already mastered several topics and next week we will reinforce the rest."
                ),
                "home_tip_2min": "At dinner spend two minutes asking short questions in English.",
            },
            "mock",
            140,
            95,
        )

    monkeypatch.setattr(family_nodes, "call_family_summary_llm", _recover_on_second_call)
    output = await run_family_summary_pipeline(req)
    assert calls["count"] == 2
    assert isinstance(output, FamilySummaryOutput)
    assert output.token_usage.input_tokens == 260
    assert output.token_usage.output_tokens == 185

    # Always invalid -> exhausts retries and raises HomeworkGenerationError (502)
    async def _always_bad(**_kwargs: Any) -> tuple[dict[str, Any], str, int, int]:
        return (
            {
                "what_we_worked_on": "En banda support vimos cosas.",
                "effort_and_consistency": "Es muy vago en casa.",
                "strengths_and_next_steps": "Sacó 90% inventado.",
                "home_tip_2min": "Estudiad en casa esta semana.",
            },
            "mock",
            50,
            50,
        )

    monkeypatch.setattr(family_nodes, "call_family_summary_llm", _always_bad)
    with pytest.raises(HomeworkGenerationError) as exc_info:
        await run_family_summary_pipeline(req)
    assert exc_info.value.status_code == 502


@pytest.mark.asyncio
async def test_internal_family_summary_endpoint_auth_and_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """POST /internal/homework/family-summary enforces internal API key and returns 200."""
    monkeypatch.setattr(settings, "LLM_PROVIDER", "mock")
    monkeypatch.setattr(settings, "INTERNAL_API_KEY", "secret-family-key")

    payload = _sample_request().model_dump(mode="json")
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        # Missing key -> 401
        r_unauth = await client.post("/internal/homework/family-summary", json=payload)
        assert r_unauth.status_code == 401

        # Wrong key -> 403
        r_forbid = await client.post(
            "/internal/homework/family-summary",
            headers={"X-Internal-API-Key": "wrong-key"},
            json=payload,
        )
        assert r_forbid.status_code == 403

        # Valid key -> 200
        r_ok = await client.post(
            "/internal/homework/family-summary",
            headers={"X-Internal-API-Key": "secret-family-key"},
            json=payload,
        )
        assert r_ok.status_code == 200
        data = r_ok.json()
        assert data["prompt_version"] == PROMPT_VERSION
        assert set(data.keys()) == {
            "what_we_worked_on",
            "effort_and_consistency",
            "strengths_and_next_steps",
            "home_tip_2min",
            "model_used",
            "prompt_version",
            "token_usage",
        }
