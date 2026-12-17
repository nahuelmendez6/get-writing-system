"""Unit tests for Anthropic Messages API client and provider integration across graphs & LLMClient."""

from __future__ import annotations

from typing import Any, cast

import httpx
import pytest

from app.core import anthropic_client
from app.core.config import settings
from app.core.llm_client import LLMClient
from app.graphs.curriculum_ingestor import nodes as ingest_nodes
from app.graphs.family_summary import nodes as family_nodes
from app.graphs.homework_generator import nodes as hw_nodes
from app.schemas.homework import FamilySummaryRequest, HomeworkGenerationRequest


class _FakeAsyncClient:
    """Stub httpx.AsyncClient capturing wire request and returning canned response."""

    captured_url: str = ""
    captured_headers: dict[str, str] = {}
    captured_json: dict[str, Any] = {}
    response_status: int = 200
    response_body: dict[str, Any] | str = {}

    def __init__(self, timeout: float = 120.0) -> None:
        self.timeout = timeout

    async def __aenter__(self) -> _FakeAsyncClient:
        return self

    async def __aexit__(self, *_args: object) -> None:
        return None

    async def post(
        self,
        url: str,
        *,
        headers: dict[str, str],
        json: dict[str, Any],
    ) -> httpx.Response:
        type(self).captured_url = url
        type(self).captured_headers = dict(headers)
        type(self).captured_json = dict(json)
        body = type(self).response_body
        if isinstance(body, str):
            return httpx.Response(
                type(self).response_status,
                text=body,
            )
        return httpx.Response(
            type(self).response_status,
            json=body,
        )


@pytest.mark.asyncio
async def test_call_anthropic_messages_strips_metadata_and_custom_headers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Strips internal metadata and non-standard ZDR headers before sending on the wire."""
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "sk-ant-test-key")
    monkeypatch.setattr(httpx, "AsyncClient", _FakeAsyncClient)

    _FakeAsyncClient.response_status = 200
    _FakeAsyncClient.response_body = {
        "content": [{"type": "text", "text": '{"ok": true}'}],
        "stop_reason": "end_turn",
        "usage": {"input_tokens": 120, "output_tokens": 45},
    }

    raw_text, in_tok, out_tok = await anthropic_client.call_anthropic_messages(
        model="claude-sonnet-4-5",
        system_prompt="You are a JSON assistant.",
        user_content="Return ok.",
        max_tokens=1024,
        temperature=1.5,
    )

    assert raw_text == '{"ok": true}'
    assert in_tok == 120
    assert out_tok == 45
    assert _FakeAsyncClient.captured_url == anthropic_client.ANTHROPIC_MESSAGES_URL
    assert "metadata" not in _FakeAsyncClient.captured_json
    assert _FakeAsyncClient.captured_json["temperature"] == 1.0
    assert _FakeAsyncClient.captured_json["max_tokens"] == 1024
    lower_headers = {k.lower(): v for k, v in _FakeAsyncClient.captured_headers.items()}
    assert lower_headers["x-api-key"] == "sk-ant-test-key"
    assert lower_headers["anthropic-version"] == anthropic_client.ANTHROPIC_API_VERSION
    assert "anthropic-beta" not in lower_headers
    assert "x-zero-data-retention" not in lower_headers
    assert "x-zdr-enforced" not in lower_headers


@pytest.mark.asyncio
async def test_call_anthropic_messages_error_paths(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Raises informative errors on missing key, HTTP 4xx, max_tokens truncation, or empty text."""
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", None)
    with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
        await anthropic_client.call_anthropic_messages(
            model="claude-sonnet-4-5",
            system_prompt="",
            user_content="Hi",
        )

    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "sk-ant-test-key")
    monkeypatch.setattr(httpx, "AsyncClient", _FakeAsyncClient)

    _FakeAsyncClient.response_status = 400
    _FakeAsyncClient.response_body = '{"error":{"message":"invalid model"}}'
    with pytest.raises(RuntimeError, match="Anthropic HTTP 400.*invalid model"):
        await anthropic_client.call_anthropic_messages(
            model="bad-model",
            system_prompt="",
            user_content="Hi",
        )

    _FakeAsyncClient.response_status = 200
    _FakeAsyncClient.response_body = {
        "content": [{"type": "text", "text": '{"partial":'}],
        "stop_reason": "max_tokens",
        "usage": {"input_tokens": 10, "output_tokens": 100},
    }
    with pytest.raises(RuntimeError, match="truncated at max_tokens"):
        await anthropic_client.call_anthropic_messages(
            model="claude-sonnet-4-5",
            system_prompt="",
            user_content="Hi",
            max_tokens=100,
        )

    _FakeAsyncClient.response_body = {
        "content": [{"type": "text", "text": "   "}],
        "stop_reason": "end_turn",
        "usage": {"input_tokens": 10, "output_tokens": 0},
    }
    with pytest.raises(RuntimeError, match="empty text content"):
        await anthropic_client.call_anthropic_messages(
            model="claude-sonnet-4-5",
            system_prompt="",
            user_content="Hi",
        )


@pytest.mark.asyncio
async def test_graphs_and_llm_client_support_anthropic(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify curriculum_ingestor, family_summary, homework_generator, and LLMClient work with Anthropic."""
    monkeypatch.setattr(settings, "LLM_PROVIDER", "anthropic")
    monkeypatch.setattr(settings, "LLM_MODEL_NAME", "claude-sonnet-4-5")
    monkeypatch.setattr(settings, "INGEST_LLM_MODEL_NAME", "claude-sonnet-4-5")

    async def _fake_call_json(**kwargs: Any) -> tuple[str, int, int]:
        return '```json\n{"status": "ok", "from": "anthropic"}\n```', 50, 25

    monkeypatch.setattr(ingest_nodes, "call_anthropic_messages", _fake_call_json)
    monkeypatch.setattr(family_nodes, "call_anthropic_messages", _fake_call_json)
    monkeypatch.setattr(hw_nodes, "call_anthropic_messages", _fake_call_json)
    monkeypatch.setattr(
        "app.core.llm_client.call_anthropic_messages", _fake_call_json
    )

    ingest_res, ingest_model, in1, out1 = await ingest_nodes._invoke_ingest_llm_json(
        system_prompt="sys",
        user_prompt="usr",
        use_mock=False,
    )
    assert ingest_res["from"] == "anthropic"
    assert ingest_model == "claude-sonnet-4-5"
    assert (in1, out1) == (50, 25)

    fam_req = FamilySummaryRequest(
        student_first_name="Lucas",
        level_name="GET 3",
        week_label="Semana 1",
        days_practiced=4,
        total_minutes=30,
        current_streak=4,
        topics_covered=["Present simple"],
        mastered_topics=["Vocabulary"],
        review_topics=[],
        common_traps_hit=[],
    )
    fam_res, fam_model, in2, out2 = await family_nodes.call_family_summary_llm(
        system_prompt="sys",
        user_prompt="usr",
        request=fam_req,
        sanitized_topics=["Present simple"],
        sanitized_mastered=["Vocabulary"],
        sanitized_review=[],
        sanitized_traps=[],
    )
    assert fam_res["from"] == "anthropic"
    assert fam_model == "claude-sonnet-4-5"
    assert (in2, out2) == (50, 25)

    hw_res, hw_model, in3, out3 = await hw_nodes.call_homework_llm(
        "sys",
        "usr",
        cast(HomeworkGenerationRequest, object()),
        [],
    )
    assert hw_res["from"] == "anthropic"
    assert hw_model == "claude-sonnet-4-5"
    assert (in3, out3) == (50, 25)

    client = LLMClient(provider="anthropic")
    json_out = await client.generate_json(prompt="hi", system_prompt="sys")
    assert json_out["from"] == "anthropic"

    async def _fake_call_text(**kwargs: Any) -> tuple[str, int, int]:
        return "Transcribed line 1", 10, 5

    monkeypatch.setattr(
        "app.core.llm_client.call_anthropic_messages", _fake_call_text
    )
    ocr_out = await client.transcribe_image(b"\x89PNG\r\n", "image/png", "sys")
    assert ocr_out == "Transcribed line 1"
    txt_out = await client.generate_text(prompt="hello", system_prompt="sys")
    assert txt_out == "Transcribed line 1"


@pytest.mark.asyncio
async def test_call_anthropic_messages_retries_without_temperature_when_deprecated(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Models rejecting `temperature` with HTTP 400 auto-retry without it and cache that fact."""
    anthropic_client._MODELS_WITHOUT_TEMPERATURE.clear()
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "sk-ant-test-key")

    seen_payloads: list[dict[str, Any]] = []

    class _TempRejectingClient:
        def __init__(self, timeout: float = 120.0) -> None:
            self.timeout = timeout

        async def __aenter__(self) -> _TempRejectingClient:
            return self

        async def __aexit__(self, *_args: object) -> None:
            return None

        async def post(
            self,
            url: str,
            *,
            headers: dict[str, str],
            json: dict[str, Any],
        ) -> httpx.Response:
            seen_payloads.append(dict(json))
            if "temperature" in json:
                return httpx.Response(
                    400,
                    json={
                        "type": "error",
                        "error": {
                            "type": "invalid_request_error",
                            "message": "`temperature` is deprecated for this model.",
                        },
                    },
                )
            return httpx.Response(
                200,
                json={
                    "content": [{"type": "text", "text": '{"ok": true}'}],
                    "stop_reason": "end_turn",
                    "usage": {"input_tokens": 15, "output_tokens": 8},
                },
            )

    monkeypatch.setattr(httpx, "AsyncClient", _TempRejectingClient)

    # First call hits 400, immediately retries without temperature, and succeeds
    raw1, in1, out1 = await anthropic_client.call_anthropic_messages(
        model="claude-sonnet-5-5",
        system_prompt="sys",
        user_content="hi",
        temperature=0.2,
    )
    assert raw1 == '{"ok": true}'
    assert (in1, out1) == (15, 8)
    assert len(seen_payloads) == 2
    assert "temperature" in seen_payloads[0]
    assert "temperature" not in seen_payloads[1]

    # Second call omits temperature upfront (1 request only)
    raw2, _, _ = await anthropic_client.call_anthropic_messages(
        model="claude-sonnet-5-5",
        system_prompt="sys",
        user_content="hi again",
        temperature=0.2,
    )
    assert raw2 == '{"ok": true}'
    assert len(seen_payloads) == 3
    assert "temperature" not in seen_payloads[2]
    anthropic_client._MODELS_WITHOUT_TEMPERATURE.clear()
