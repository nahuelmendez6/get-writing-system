"""Minimal async HTTP helper for Anthropic Messages API with ZDR compliance."""

from __future__ import annotations

from typing import Any

import httpx

from app.core.config import settings
from app.core.zdr import ZDRClientManager

ANTHROPIC_MESSAGES_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_API_VERSION = "2023-06-01"

# Models detected at runtime as rejecting `temperature` (e.g. Claude 5.x series).
_MODELS_WITHOUT_TEMPERATURE: set[str] = set()


async def call_anthropic_messages(
    *,
    model: str,
    system_prompt: str,
    user_content: str | list[dict[str, Any]],
    max_tokens: int = 8192,
    timeout: float = 120.0,
    temperature: float | None = None,
) -> tuple[str, int, int]:
    """Call Anthropic Messages API and return (raw_text, input_tokens, output_tokens)."""
    api_key = settings.ANTHROPIC_API_KEY
    if not api_key:
        raise ValueError("ANTHROPIC_API_KEY is not configured.")

    base_payload: dict[str, Any] = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": user_content}],
    }
    if system_prompt:
        base_payload["system"] = system_prompt
    if temperature is not None and model not in _MODELS_WITHOUT_TEMPERATURE:
        base_payload["temperature"] = min(max(float(temperature), 0.0), 1.0)

    payload = ZDRClientManager.build_request_payload("anthropic", base_payload)
    headers = ZDRClientManager.get_zdr_headers(
        "anthropic",
        custom_headers={
            "x-api-key": api_key,
            "anthropic-version": ANTHROPIC_API_VERSION,
            "content-type": "application/json",
        },
    )
    ZDRClientManager.validate_call_compliance(
        provider="anthropic",
        payload=payload,
        headers=headers,
    )

    # Anthropic Messages API validates `metadata` strictly and typically rejects
    # non-standard keys like `zero_retention`. Strip internal marker before wire send
    # (same pattern as dropping `store_logs` for Gemini).
    wire_payload = {k: v for k, v in payload.items() if k != "metadata"}
    # Strip non-standard / legacy beta headers that are not needed for plain calls.
    wire_headers = {
        k: v
        for k, v in headers.items()
        if k.lower()
        not in {"anthropic-beta", "x-zero-data-retention", "x-zdr-enforced"}
    }

    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            ANTHROPIC_MESSAGES_URL,
            headers=wire_headers,
            json=wire_payload,
        )
        if (
            resp.status_code == 400
            and "temperature" in wire_payload
            and "temperature" in resp.text.lower()
        ):
            _MODELS_WITHOUT_TEMPERATURE.add(model)
            retry_payload = {k: v for k, v in wire_payload.items() if k != "temperature"}
            resp = await client.post(
                ANTHROPIC_MESSAGES_URL,
                headers=wire_headers,
                json=retry_payload,
            )

    if resp.status_code != 200:
        raise RuntimeError(
            f"Anthropic HTTP {resp.status_code} on model {model}: {resp.text[:500]}"
        )

    data = resp.json()
    stop_reason = data.get("stop_reason")
    if stop_reason == "max_tokens":
        raise RuntimeError(
            f"Anthropic response truncated at max_tokens={max_tokens} on model {model}."
        )

    content_blocks = data.get("content", [])
    raw_text = "".join(
        str(block.get("text", ""))
        for block in content_blocks
        if isinstance(block, dict) and block.get("type") == "text"
    )
    if not raw_text.strip():
        raise RuntimeError(
            f"Anthropic returned empty text content on model {model} "
            f"(stop_reason={stop_reason})."
        )

    usage = data.get("usage") or {}
    in_tok = int(usage.get("input_tokens") or 0)
    out_tok = int(usage.get("output_tokens") or 0)
    return raw_text, in_tok, out_tok
