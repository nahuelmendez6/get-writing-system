"""LangGraph node implementations for family_summary_graph (HW-AI-03)."""

import json
from typing import Any

import httpx

from app.core.anthropic_client import call_anthropic_messages
from app.core.config import settings
from app.core.logging import logger
from app.core.sanitizer import PIISanitizer
from app.core.token_counter import TokenCounter
from app.core.zdr import ZDRClientManager, enforce_zdr_policy
from app.graphs.family_summary.guardrails import validate_family_summary
from app.graphs.family_summary.mock_generator import generate_mock_family_summary
from app.graphs.family_summary.prompts import (
    PROMPT_VERSION,
    build_family_summary_system_prompt,
    build_family_summary_user_prompt,
)
from app.graphs.family_summary.state import FamilySummaryGraphState
from app.schemas.homework import FamilySummaryRequest, HomeworkTokenUsage


def _strip_json_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned


def _sanitize_topic_list(values: list[str]) -> list[str]:
    cleaned: list[str] = []
    for item in values:
        res = PIISanitizer.sanitize(item, force=True)
        if res.clean_text.strip():
            cleaned.append(res.clean_text.strip())
    return cleaned


def _get_gemini_candidate_models() -> list[str]:
    defaults = [
        settings.LLM_MODEL_NAME,
        "gemini-3.5-flash",
        "gemini-3-flash-preview",
        "gemini-3.5-flash-lite",
    ]
    seen: set[str] = set()
    models: list[str] = []
    for candidate in defaults:
        if candidate and candidate not in seen:
            seen.add(candidate)
            models.append(candidate)
    return models


async def call_family_summary_llm(
    *,
    system_prompt: str,
    user_prompt: str,
    request: FamilySummaryRequest,
    sanitized_topics: list[str],
    sanitized_mastered: list[str],
    sanitized_review: list[str],
    sanitized_traps: list[str],
) -> tuple[dict[str, Any], str, int, int]:
    """Invoke configured LLM with ZDR enforcement returning (raw_dict, model, in, out)."""
    provider = settings.LLM_PROVIDER.lower()
    timeout = float(min(settings.LLM_TIMEOUT_SECONDS, 15))

    with enforce_zdr_policy(provider):
        headers = ZDRClientManager.get_zdr_headers(provider)

        if provider == "mock":
            ZDRClientManager.validate_call_compliance(
                provider="mock",
                payload={"store": False},
                headers=headers,
            )
            mock_summary = generate_mock_family_summary(
                request,
                sanitized_topics=sanitized_topics,
                sanitized_mastered=sanitized_mastered,
                sanitized_review=sanitized_review,
                sanitized_traps=sanitized_traps,
            )
            in_tokens = TokenCounter.count_tokens(f"{system_prompt}\n{user_prompt}")
            out_tokens = TokenCounter.count_tokens(
                json.dumps(mock_summary, ensure_ascii=False)
            )
            return mock_summary, "mock", in_tokens, out_tokens

        if provider == "gemini":
            api_key = settings.GEMINI_API_KEY
            if not api_key:
                raise ValueError("GEMINI_API_KEY is not configured.")

            full_prompt = f"{system_prompt}\n\n{user_prompt}"
            base_payload: dict[str, Any] = {
                "contents": [{"parts": [{"text": full_prompt}]}],
                "generationConfig": {
                    "temperature": settings.LLM_TEMPERATURE,
                    "responseMimeType": "application/json",
                },
            }
            payload = ZDRClientManager.build_request_payload("gemini", base_payload)
            ZDRClientManager.validate_call_compliance(
                provider="gemini",
                payload=payload,
                headers=headers,
            )
            wire_payload = {k: v for k, v in payload.items() if k != "store_logs"}

            last_error: Exception | None = None
            async with httpx.AsyncClient(timeout=timeout) as client:
                for model in _get_gemini_candidate_models():
                    url = (
                        f"https://generativelanguage.googleapis.com/v1beta/models/"
                        f"{model}:generateContent?key={api_key}"
                    )
                    try:
                        resp = await client.post(
                            url, headers=headers, json=wire_payload
                        )
                        if resp.status_code == 200:
                            data = resp.json()
                            candidates = data.get("candidates", [])
                            if not candidates:
                                continue
                            parts = (
                                candidates[0].get("content", {}).get("parts", [])
                            )
                            raw_text = "".join(
                                str(p.get("text", "")) for p in parts
                            )
                            parsed = json.loads(_strip_json_fences(raw_text))
                            usage_meta = data.get("usageMetadata", {})
                            in_tok = int(
                                usage_meta.get(
                                    "promptTokenCount",
                                    TokenCounter.count_tokens(full_prompt),
                                )
                            )
                            out_tok = int(
                                usage_meta.get(
                                    "candidatesTokenCount",
                                    TokenCounter.count_tokens(raw_text),
                                )
                            )
                            return parsed, model, in_tok, out_tok
                        last_error = RuntimeError(
                            f"Gemini HTTP {resp.status_code} on model {model}"
                        )
                    except Exception as exc:
                        last_error = exc
            raise RuntimeError(
                f"Gemini family summary failed across candidates: {last_error}"
            )

        if provider == "openai":
            api_key = settings.OPENAI_API_KEY
            if not api_key:
                raise ValueError("OPENAI_API_KEY is not configured.")
            base_url = (
                settings.OPENAI_API_BASE or "https://api.openai.com/v1"
            ).rstrip("/")
            base_payload = {
                "model": settings.LLM_MODEL_NAME,
                "temperature": settings.LLM_TEMPERATURE,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
            payload = ZDRClientManager.build_request_payload("openai", base_payload)
            ZDRClientManager.validate_call_compliance(
                provider="openai",
                payload=payload,
                headers=headers,
            )
            req_headers = {
                **headers,
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            }
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    f"{base_url}/chat/completions",
                    headers=req_headers,
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
                raw_text = str(data["choices"][0]["message"]["content"])
                parsed = json.loads(_strip_json_fences(raw_text))
                usage = data.get("usage", {})
                in_tok = int(
                    usage.get(
                        "prompt_tokens",
                        TokenCounter.count_tokens(f"{system_prompt}\n{user_prompt}"),
                    )
                )
                out_tok = int(
                    usage.get(
                        "completion_tokens",
                        TokenCounter.count_tokens(raw_text),
                    )
                )
                return parsed, settings.LLM_MODEL_NAME, in_tok, out_tok

        if provider == "anthropic":
            model_name = settings.LLM_MODEL_NAME
            raw_text, in_tok, out_tok = await call_anthropic_messages(
                model=model_name,
                system_prompt=(
                    f"{system_prompt}\n\n"
                    "Respond ONLY with a single valid JSON object. "
                    "Do not wrap it in markdown or add commentary."
                ),
                user_content=user_prompt,
                max_tokens=2048,
                timeout=timeout,
                temperature=settings.LLM_TEMPERATURE,
            )
            parsed = json.loads(_strip_json_fences(raw_text))
            if not isinstance(parsed, dict):
                raise ValueError(
                    "Anthropic family summary output was not a JSON object."
                )
            return (
                parsed,
                model_name,
                in_tok or TokenCounter.count_tokens(f"{system_prompt}\n{user_prompt}"),
                out_tok or TokenCounter.count_tokens(raw_text),
            )

        raise ValueError(f"Unsupported LLM_PROVIDER for family_summary: {provider}")


async def prepare_family_context_node(
    state: FamilySummaryGraphState,
) -> dict[str, Any]:
    """Node 1: Sanitize topic lists and assemble versioned British English prompt."""
    request = FamilySummaryRequest.model_validate(state["request"])
    sanitized_topics = _sanitize_topic_list(request.topics_covered)
    sanitized_mastered = _sanitize_topic_list(request.mastered_topics)
    sanitized_review = _sanitize_topic_list(request.review_topics)
    sanitized_traps = _sanitize_topic_list(request.common_traps_hit)

    system_prompt = build_family_summary_system_prompt()
    user_prompt = build_family_summary_user_prompt(
        request=request,
        sanitized_topics=sanitized_topics,
        sanitized_mastered=sanitized_mastered,
        sanitized_review=sanitized_review,
        sanitized_traps=sanitized_traps,
    )

    logger.info(
        "Family summary context prepared: level=%s days=%d quiz_present=%s "
        "prompt_version=%s",
        request.level_name,
        request.days_practiced,
        request.friday_quiz_score is not None,
        PROMPT_VERSION,
    )
    return {
        "prompt_version": PROMPT_VERSION,
        "system_prompt": system_prompt,
        "assembled_prompt": user_prompt,
        "sanitized_topics": sanitized_topics,
        "sanitized_mastered": sanitized_mastered,
        "sanitized_review": sanitized_review,
        "sanitized_traps": sanitized_traps,
        "retry_count": state.get("retry_count", 0),
        "validation_errors": [],
        "validation_passed": False,
        "input_tokens": state.get("input_tokens", 0),
        "output_tokens": state.get("output_tokens", 0),
        "total_tokens": state.get("total_tokens", 0),
        "estimated_cost_usd": state.get("estimated_cost_usd", 0.0),
        "estimated_cost_eur": state.get("estimated_cost_eur", 0.0),
        "zdr_enforced": settings.ENFORCE_ZDR,
    }


async def generate_family_summary_node(
    state: FamilySummaryGraphState,
) -> dict[str, Any]:
    """Node 2: Invoke ZDR LLM and accumulate BE-14 token/cost metrics."""
    request = FamilySummaryRequest.model_validate(state["request"])
    retry_count = int(state.get("retry_count", 0))
    prior_errors = list(state.get("validation_errors", []))
    sanitized_topics = list(state.get("sanitized_topics", request.topics_covered))
    sanitized_mastered = list(state.get("sanitized_mastered", request.mastered_topics))
    sanitized_review = list(state.get("sanitized_review", request.review_topics))
    sanitized_traps = list(state.get("sanitized_traps", request.common_traps_hit))
    system_prompt = state.get("system_prompt") or build_family_summary_system_prompt()

    user_prompt = (
        build_family_summary_user_prompt(
            request=request,
            sanitized_topics=sanitized_topics,
            sanitized_mastered=sanitized_mastered,
            sanitized_review=sanitized_review,
            sanitized_traps=sanitized_traps,
            retry_feedback=prior_errors,
        )
        if retry_count > 0 and prior_errors
        else state.get("assembled_prompt")
        or build_family_summary_user_prompt(
            request=request,
            sanitized_topics=sanitized_topics,
            sanitized_mastered=sanitized_mastered,
            sanitized_review=sanitized_review,
            sanitized_traps=sanitized_traps,
        )
    )

    prev_in = int(state.get("input_tokens", 0))
    prev_out = int(state.get("output_tokens", 0))
    prev_usd = float(state.get("estimated_cost_usd", 0.0))
    prev_eur = float(state.get("estimated_cost_eur", 0.0))

    try:
        raw_draft, model_used, in_tok, out_tok = await call_family_summary_llm(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            request=request,
            sanitized_topics=sanitized_topics,
            sanitized_mastered=sanitized_mastered,
            sanitized_review=sanitized_review,
            sanitized_traps=sanitized_traps,
        )
    except Exception as exc:
        err_msg = f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__
        logger.warning(
            "Family summary LLM call failed on attempt %d: %s",
            retry_count + 1,
            err_msg,
        )
        return {
            "draft_summary": None,
            "model_used": settings.LLM_MODEL_NAME,
            "validation_errors": [f"LLM invocation error: {err_msg}"],
            "validation_passed": False,
        }

    attempt_usd = TokenCounter.calculate_cost_usd(in_tok, out_tok, model_used)
    attempt_eur = TokenCounter.usd_to_eur(attempt_usd)
    total_in = prev_in + in_tok
    total_out = prev_out + out_tok
    total_tokens = total_in + total_out
    total_usd = round(prev_usd + attempt_usd, 6)
    total_eur = round(prev_eur + attempt_eur, 6)

    normalized_draft = dict(raw_draft)
    normalized_draft["model_used"] = model_used
    normalized_draft["prompt_version"] = state.get("prompt_version", PROMPT_VERSION)
    normalized_draft["token_usage"] = HomeworkTokenUsage(
        input_tokens=total_in,
        output_tokens=total_out,
        total_tokens=total_tokens,
        estimated_cost_eur=total_eur,
        estimated_cost_usd=total_usd,
    ).model_dump()

    return {
        "draft_summary": normalized_draft,
        "model_used": model_used,
        "input_tokens": total_in,
        "output_tokens": total_out,
        "total_tokens": total_tokens,
        "estimated_cost_usd": total_usd,
        "estimated_cost_eur": total_eur,
        "zdr_enforced": settings.ENFORCE_ZDR,
    }


async def validate_family_summary_node(
    state: FamilySummaryGraphState,
) -> dict[str, Any]:
    """Node 3: Validate mobile length, warm British English tone, privacy, and facts."""
    request = FamilySummaryRequest.model_validate(state["request"])
    retry_count = int(state.get("retry_count", 0))
    draft = state.get("draft_summary")

    if draft is None:
        errors = list(state.get("validation_errors", [])) or [
            "Generated draft_summary is empty or missing."
        ]
        return {
            "validation_passed": False,
            "validation_errors": errors,
            "retry_count": retry_count + 1,
            "final_output": None,
        }

    validated, errors = validate_family_summary(
        draft_summary=draft,
        request=request,
    )
    if errors or validated is None:
        logger.warning(
            "Family summary validation failed (attempt=%d, error_count=%d)",
            retry_count + 1,
            len(errors),
        )
        return {
            "validation_passed": False,
            "validation_errors": errors,
            "retry_count": retry_count + 1,
            "final_output": None,
        }

    return {
        "validation_passed": True,
        "validation_errors": [],
        "final_output": validated.model_dump(mode="json"),
    }
