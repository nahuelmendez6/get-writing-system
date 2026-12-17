"""LangGraph node implementations for homework_generator_graph (HW-AI-02).

Nodes:
1. ``prepare_syllabus_context_node``: PII sanitization + versioned prompt assembly.
2. ``generate_pack_node``: ZDR-enforced LLM structured JSON invocation + token accounting.
3. ``deterministic_validator_node``: Pure-Python schema, syllabus, mix, and length checks.
4. ``pedagogical_guardrail_node``: Child safety, British English, traps, and band rules.
"""

import json
from typing import Any

import httpx

from app.core.anthropic_client import call_anthropic_messages
from app.core.config import settings
from app.core.llm_client import _strip_markdown_json
from app.core.logging import logger
from app.core.sanitizer import PIISanitizer
from app.core.token_counter import TokenCounter
from app.core.zdr import ZDRClientManager, enforce_zdr_policy
from app.graphs.homework_generator.guardrails import (
    validate_deterministic_rules,
    validate_pedagogical_guardrails,
)
from app.graphs.homework_generator.mock_generator import generate_mock_homework_pack
from app.graphs.homework_generator.prompts import (
    PROMPT_VERSION,
    build_homework_system_prompt,
    build_homework_user_prompt,
)
from app.graphs.homework_generator.state import HomeworkGraphState
from app.schemas.homework import (
    HomeworkGenerationRequest,
    HomeworkPackOutput,
    HomeworkTokenUsage,
)


def _get_gemini_candidate_models() -> list[str]:
    defaults = [
        settings.LLM_MODEL_NAME,
        "gemini-3.1-flash-lite",
        "gemini-3.5-flash-lite",
        "gemini-3-flash-preview",
        "gemini-3.5-flash",
    ]
    seen: set[str] = set()
    models: list[str] = []
    for candidate in defaults:
        if candidate and candidate not in seen:
            seen.add(candidate)
            models.append(candidate)
    return models


async def call_homework_llm(
    system_prompt: str,
    user_prompt: str,
    request: HomeworkGenerationRequest,
    sanitized_previous_prompts: list[str],
) -> tuple[dict[str, Any], str, int, int]:
    """Invoke configured LLM provider with strict ZDR compliance.

    Returns ``(raw_pack_dict, model_used, input_tokens, output_tokens)``.
    """
    provider = settings.LLM_PROVIDER.lower()
    timeout = float(min(settings.LLM_TIMEOUT_SECONDS, 11))

    with enforce_zdr_policy(provider):
        headers = ZDRClientManager.get_zdr_headers(provider)

        if provider == "mock":
            ZDRClientManager.validate_call_compliance(
                provider="mock",
                payload={"store": False},
                headers=headers,
            )
            mock_pack = generate_mock_homework_pack(request, sanitized_previous_prompts)
            in_tokens = TokenCounter.count_tokens(f"{system_prompt}\n{user_prompt}")
            out_tokens = TokenCounter.count_tokens(json.dumps(mock_pack, ensure_ascii=False))
            return mock_pack, "mock", in_tokens, out_tokens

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

            # Gemini REST generateContent rejects unknown top-level keys such as store_logs;
            # keep governance compliance in headers and send clean wire payload.
            wire_payload = {k: v for k, v in payload.items() if k != "store_logs"}

            last_error: Exception | None = None
            async with httpx.AsyncClient(timeout=timeout) as client:
                for model in _get_gemini_candidate_models():
                    url = (
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
                        f"?key={api_key}"
                    )
                    try:
                        resp = await client.post(url, headers=headers, json=wire_payload)
                        if resp.status_code == 200:
                            data = resp.json()
                            candidates = data.get("candidates", [])
                            if not candidates:
                                continue
                            raw_text = (
                                candidates[0]
                                .get("content", {})
                                .get("parts", [{}])[0]
                                .get("text", "{}")
                            )
                            parsed = json.loads(_strip_markdown_json(raw_text))
                            if not isinstance(parsed, dict):
                                raise ValueError("Gemini output was not a JSON object.")

                            usage = data.get("usageMetadata", {})
                            in_tokens = int(
                                usage.get("promptTokenCount")
                                or TokenCounter.count_tokens(full_prompt)
                            )
                            out_tokens = int(
                                usage.get("candidatesTokenCount")
                                or TokenCounter.count_tokens(raw_text)
                            )
                            return parsed, model, in_tokens, out_tokens

                        if resp.status_code in {404, 429, 503}:
                            last_error = ValueError(
                                f"Gemini model {model} returned HTTP {resp.status_code}."
                            )
                            continue
                        resp.raise_for_status()
                    except Exception as exc:
                        last_error = exc
                        continue

            if last_error is not None:
                raise last_error
            raise ValueError("All Gemini models failed for homework generation.")

        if provider == "openai":
            api_key = settings.OPENAI_API_KEY or "no-key-required"
            base_url = (settings.OPENAI_API_BASE or "https://api.openai.com/v1").rstrip("/")
            model = settings.LLM_MODEL_NAME
            url = f"{base_url}/chat/completions"

            req_headers = ZDRClientManager.get_zdr_headers(
                "openai",
                custom_headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
            )
            base_payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": settings.LLM_TEMPERATURE,
                "response_format": {"type": "json_object"},
            }
            payload = ZDRClientManager.build_request_payload("openai", base_payload)
            ZDRClientManager.validate_call_compliance(
                provider="openai",
                payload=payload,
                headers=req_headers,
            )

            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(url, headers=req_headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
                raw_content = str(data["choices"][0]["message"]["content"])
                parsed = json.loads(_strip_markdown_json(raw_content))
                if not isinstance(parsed, dict):
                    raise ValueError("OpenAI output was not a JSON object.")

                usage = data.get("usage", {})
                in_tokens = int(
                    usage.get("prompt_tokens")
                    or TokenCounter.count_tokens(f"{system_prompt}\n{user_prompt}")
                )
                out_tokens = int(
                    usage.get("completion_tokens")
                    or TokenCounter.count_tokens(raw_content)
                )
                return parsed, model, in_tokens, out_tokens

        if provider == "anthropic":
            model = settings.LLM_MODEL_NAME
            raw_content, in_tokens, out_tokens = await call_anthropic_messages(
                model=model,
                system_prompt=(
                    f"{system_prompt}\n\n"
                    "Respond ONLY with a single valid JSON object. "
                    "Do not wrap it in markdown or add commentary."
                ),
                user_content=user_prompt,
                max_tokens=8192,
                timeout=timeout,
                temperature=settings.LLM_TEMPERATURE,
            )
            parsed = json.loads(_strip_markdown_json(raw_content))
            if not isinstance(parsed, dict):
                raise ValueError("Anthropic output was not a JSON object.")
            return (
                parsed,
                model,
                in_tokens or TokenCounter.count_tokens(f"{system_prompt}\n{user_prompt}"),
                out_tokens or TokenCounter.count_tokens(raw_content),
            )

        raise ValueError(f"Unsupported LLM provider for homework generation: {provider}")


async def prepare_syllabus_context_node(state: HomeworkGraphState) -> dict[str, Any]:
    """Node 1: Sanitize free-text inputs and assemble versioned syllabus prompts."""
    request = HomeworkGenerationRequest.model_validate(state["request"])

    total_pii = 0
    sanitized_notes: str | None = None
    if request.teacher_notes:
        notes_res = PIISanitizer.sanitize(request.teacher_notes, force=True)
        sanitized_notes = notes_res.clean_text
        total_pii += notes_res.pii_detected_count

    sanitized_prev: list[str] = []
    for prev_prompt in request.previous_prompts_to_avoid:
        prev_res = PIISanitizer.sanitize(prev_prompt, force=True)
        sanitized_prev.append(prev_res.clean_text)
        total_pii += prev_res.pii_detected_count

    system_prompt = build_homework_system_prompt(request)
    assembled_prompt = build_homework_user_prompt(
        request=request,
        sanitized_teacher_notes=sanitized_notes,
        sanitized_previous_prompts=sanitized_prev,
        retry_feedback=None,
    )

    logger.info(
        "Homework context prepared: profile=%s pack_type=%s band=%s exercises=%d "
        "weekly_items=%d srs_items=%d prompt_version=%s pii_redacted=%d",
        request.profile.code,
        request.pack_type,
        request.difficulty_band,
        request.exercise_count,
        len(request.weekly_items),
        len(request.srs_review_items),
        PROMPT_VERSION,
        total_pii,
    )

    return {
        "prompt_version": PROMPT_VERSION,
        "system_prompt": system_prompt,
        "assembled_prompt": assembled_prompt,
        "sanitized_teacher_notes": sanitized_notes,
        "sanitized_previous_prompts": sanitized_prev,
        "sanitized_pii_count": total_pii,
        "retry_count": state.get("retry_count", 0),
        "validation_errors": [],
        "deterministic_passed": False,
        "guardrail_passed": False,
        "input_tokens": state.get("input_tokens", 0),
        "output_tokens": state.get("output_tokens", 0),
        "total_tokens": state.get("total_tokens", 0),
        "estimated_cost_usd": state.get("estimated_cost_usd", 0.0),
        "estimated_cost_eur": state.get("estimated_cost_eur", 0.0),
        "zdr_enforced": settings.ENFORCE_ZDR,
    }


async def generate_pack_node(state: HomeworkGraphState) -> dict[str, Any]:
    """Node 2: Call ZDR-compliant LLM with structured outputs and accumulate BE-14 metrics."""
    request = HomeworkGenerationRequest.model_validate(state["request"])
    retry_count = state.get("retry_count", 0)
    prior_errors = state.get("validation_errors", [])
    sanitized_notes = state.get("sanitized_teacher_notes")
    sanitized_prev = state.get("sanitized_previous_prompts", [])
    system_prompt = state.get("system_prompt") or build_homework_system_prompt(request)

    user_prompt = (
        build_homework_user_prompt(
            request=request,
            sanitized_teacher_notes=sanitized_notes,
            sanitized_previous_prompts=sanitized_prev,
            retry_feedback=prior_errors,
        )
        if retry_count > 0 and prior_errors
        else state.get("assembled_prompt")
        or build_homework_user_prompt(
            request=request,
            sanitized_teacher_notes=sanitized_notes,
            sanitized_previous_prompts=sanitized_prev,
        )
    )

    prev_in = state.get("input_tokens", 0)
    prev_out = state.get("output_tokens", 0)
    prev_usd = state.get("estimated_cost_usd", 0.0)
    prev_eur = state.get("estimated_cost_eur", 0.0)

    try:
        raw_pack, model_used, in_tokens, out_tokens = await call_homework_llm(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            request=request,
            sanitized_previous_prompts=sanitized_prev,
        )
    except Exception as exc:
        err_msg = f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__
        logger.warning(
            "Homework LLM generation failed on attempt %d (profile=%s): %s",
            retry_count + 1,
            request.profile.code,
            err_msg,
        )
        return {
            "draft_pack": None,
            "model_used": settings.LLM_MODEL_NAME,
            "validation_errors": [f"LLM invocation error: {err_msg}"],
            "deterministic_passed": False,
            "guardrail_passed": False,
        }

    attempt_usd = TokenCounter.calculate_cost_usd(in_tokens, out_tokens, model_used)
    attempt_eur = TokenCounter.usd_to_eur(attempt_usd)

    total_in = prev_in + in_tokens
    total_out = prev_out + out_tokens
    total_tokens = total_in + total_out
    total_usd = round(prev_usd + attempt_usd, 6)
    total_eur = round(prev_eur + attempt_eur, 6)

    # Stamp authoritative metadata and BE-14 token_usage on draft before validation
    normalized_draft = dict(raw_pack)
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
        "assembled_prompt": user_prompt,
        "draft_pack": normalized_draft,
        "model_used": model_used,
        "input_tokens": total_in,
        "output_tokens": total_out,
        "total_tokens": total_tokens,
        "estimated_cost_usd": total_usd,
        "estimated_cost_eur": total_eur,
        "validation_errors": [],
    }


async def deterministic_validator_node(state: HomeworkGraphState) -> dict[str, Any]:
    """Node 3: Pure-Python deterministic validation without LLM calls."""
    request = HomeworkGenerationRequest.model_validate(state["request"])
    retry_count = state.get("retry_count", 0)
    sanitized_prev = state.get("sanitized_previous_prompts", [])
    draft_pack = state.get("draft_pack")

    if draft_pack is None and state.get("validation_errors"):
        errors = list(state["validation_errors"])
    else:
        validated_pack, errors = validate_deterministic_rules(
            draft_pack=draft_pack,
            request=request,
            sanitized_previous_prompts=sanitized_prev,
        )
        if validated_pack is not None and not errors:
            return {
                "draft_pack": validated_pack.model_dump(),
                "deterministic_passed": True,
                "validation_errors": [],
            }

    logger.warning(
        "Homework deterministic_validator failed (attempt=%d, profile=%s, error_count=%d)",
        retry_count + 1,
        request.profile.code,
        len(errors),
    )
    return {
        "deterministic_passed": False,
        "guardrail_passed": False,
        "validation_errors": errors,
        "retry_count": retry_count + 1,
    }


async def pedagogical_guardrail_node(state: HomeworkGraphState) -> dict[str, Any]:
    """Node 4: Child safety, British English, GET 3 traps, and band differentiation check."""
    request = HomeworkGenerationRequest.model_validate(state["request"])
    retry_count = state.get("retry_count", 0)
    draft_pack = state.get("draft_pack")

    if not draft_pack:
        return {
            "guardrail_passed": False,
            "validation_errors": ["No validated draft_pack available for pedagogical guardrail."],
            "retry_count": retry_count + 1,
        }

    pack = HomeworkPackOutput.model_validate(draft_pack)
    guardrail_errors = validate_pedagogical_guardrails(pack, request)

    if not guardrail_errors:
        return {
            "guardrail_passed": True,
            "validation_errors": [],
            "final_output": pack.model_dump(),
        }

    logger.warning(
        "Homework pedagogical_guardrail failed (attempt=%d, profile=%s, error_count=%d)",
        retry_count + 1,
        request.profile.code,
        len(guardrail_errors),
    )
    return {
        "guardrail_passed": False,
        "validation_errors": guardrail_errors,
        "retry_count": retry_count + 1,
    }
