"""LangGraph 4-node implementation for curriculum_ingestor_graph (HW-AI-04).

Nodes:
1. extract_and_chunk_node: DocumentExtractor + PII sanitization + map-reduce unit indexing (>45k chars)
2. generate_structure_node: ZDR LLM call using settings.INGEST_LLM_MODEL_NAME (gemini-3-flash-preview)
3. validate_contract_node: Pure-Python CurriculumSeedSchema v1.0 & update-mode invariant validation
4. pedagogical_audit_node: British English, PII, examples, scaffolding, and unit-size warnings
"""

from __future__ import annotations

import json
import re
from typing import Any, Final

import httpx

from app.core.anthropic_client import call_anthropic_messages
from app.core.config import settings
from app.core.document_extractor import (
    DocumentExtractor,
    serialize_extracted_batch_for_state,
)
from app.core.logging import logger
from app.core.token_counter import TokenCounter
from app.core.zdr import ZDRClientManager, enforce_zdr_policy
from app.graphs.curriculum_ingestor.guardrails import (
    audit_curriculum_pedagogy,
    validate_curriculum_contract,
)
from app.graphs.curriculum_ingestor.mock_generator import generate_mock_curriculum_seed
from app.graphs.curriculum_ingestor.prompts import (
    PROMPT_VERSION,
    build_chunk_map_system_prompt,
    build_curriculum_system_prompt,
    build_curriculum_user_prompt,
)
from app.graphs.curriculum_ingestor.state import CurriculumIngestorGraphState
from app.schemas.curriculum_ingest import CurriculumIngestRequest

MAP_REDUCE_CHAR_THRESHOLD: Final[int] = 45_000
CHUNK_TARGET_CHARS: Final[int] = 16_000
INGEST_HTTP_TIMEOUT_SECONDS: Final[float] = 120.0

_UNIT_BOUNDARY_RE = re.compile(
    r"(?m)(?=^(?:--- Page \d+ ---|#{1,4}\s*(?:Unit|Unidad|Bridging|Module|Phonics|Term|Festivity|Halloween|Christmas|Easter|Carnival|Valentine|Summer)\b|(?:Unit|Unidad|Bridging Module)\s+\d+))"
)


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


def _get_ingest_gemini_candidate_models() -> list[str]:
    defaults = [
        settings.INGEST_LLM_MODEL_NAME,
        "gemini-3-flash-preview",
        settings.LLM_MODEL_NAME,
        "gemini-3.5-flash",
    ]
    seen: set[str] = set()
    models: list[str] = []
    for candidate in defaults:
        if candidate and candidate not in seen:
            seen.add(candidate)
            models.append(candidate)
    return models


def _split_document_into_chunks(
    doc_header: str,
    text: str,
    max_chunk_chars: int = CHUNK_TARGET_CHARS,
) -> list[str]:
    """Split a long document along page/unit boundaries without dropping content."""
    if len(text) <= max_chunk_chars:
        return [f"{doc_header}\n{text}"]

    segments = [seg for seg in _UNIT_BOUNDARY_RE.split(text) if seg.strip()]
    if not segments:
        segments = [text]

    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for seg in segments:
        if len(seg) > max_chunk_chars:
            # Flush pending
            if current:
                chunks.append(f"{doc_header}\n" + "\n".join(current))
                current = []
                current_len = 0
            # Hard-slice oversized segment cleanly
            for start in range(0, len(seg), max_chunk_chars):
                chunks.append(f"{doc_header}\n{seg[start : start + max_chunk_chars]}")
            continue

        if current and current_len + len(seg) > max_chunk_chars:
            chunks.append(f"{doc_header}\n" + "\n".join(current))
            current = [seg]
            current_len = len(seg)
        else:
            current.append(seg)
            current_len += len(seg)

    if current:
        chunks.append(f"{doc_header}\n" + "\n".join(current))
    return chunks


def _deterministic_compact_index(
    extracted_documents: list[dict[str, Any]],
    max_chars: int = MAP_REDUCE_CHAR_THRESHOLD,
) -> str:
    """Compact oversized extracted documents deterministically (preserving headings, tables & pages)."""
    per_doc_budget = max(3000, max_chars // max(1, len(extracted_documents)))
    sections: list[str] = []
    for doc in extracted_documents:
        header = (
            f"=== FILE: {doc['filename']} (role={doc['doc_role']}, "
            f"pages={doc['page_count']}) ==="
        )
        text = str(doc.get("clean_text", ""))
        if len(text) <= per_doc_budget:
            sections.append(f"{header}\n{text}")
            continue

        # Keep headings, page markers, markdown tables, and high-signal lines first
        important_lines: list[str] = []
        used_chars = 0
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            is_key = (
                stripped.startswith("--- Page")
                or stripped.startswith("#")
                or stripped.startswith("|")
                or bool(
                    re.search(
                        r"\b(?:unit|module|bridging|phonics|vocabulary|grammar|term|"
                        r"lesson|objective|words|reading|writing|listening|review|"
                        r"festivity|festival|halloween|christmas|xmas|navidad|easter|"
                        r"pascua|carnival|carnaval|valentine|thanksgiving|bonfire|"
                        r"patrick|summer|holiday|vacation|vacaciones)\b",
                        stripped,
                        re.IGNORECASE,
                    )
                )
            )
            if is_key or used_chars < per_doc_budget // 2:
                if used_chars + len(stripped) + 1 > per_doc_budget:
                    break
                important_lines.append(stripped)
                used_chars += len(stripped) + 1
        sections.append(f"{header}\n" + "\n".join(important_lines))
    return "\n\n".join(sections)


async def _invoke_ingest_llm_json(
    *,
    system_prompt: str,
    user_prompt: str,
    use_mock: bool = False,
) -> tuple[dict[str, Any], str, int, int]:
    """Call configured LLM with ZDR headers using settings.INGEST_LLM_MODEL_NAME."""
    provider = "mock" if use_mock else settings.LLM_PROVIDER.lower()
    timeout = max(float(settings.LLM_TIMEOUT_SECONDS), INGEST_HTTP_TIMEOUT_SECONDS)

    with enforce_zdr_policy(provider):
        headers = ZDRClientManager.get_zdr_headers(provider)

        if provider == "mock":
            ZDRClientManager.validate_call_compliance(
                provider="mock",
                payload={"store": False},
                headers=headers,
            )
            in_tok = TokenCounter.count_tokens(f"{system_prompt}\n{user_prompt}")
            return {}, "mock", in_tok, 0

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
                for model in _get_ingest_gemini_candidate_models():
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
                            parts = candidates[0].get("content", {}).get("parts", [])
                            raw_text = "".join(str(p.get("text", "")) for p in parts)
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
                            f"Gemini HTTP {resp.status_code} on model {model}: "
                            f"{resp.text[:300]}"
                        )
                    except Exception as exc:
                        last_error = exc
            raise RuntimeError(
                f"Gemini curriculum ingestion failed across models: {last_error}"
            )

        if provider == "openai":
            api_key = settings.OPENAI_API_KEY
            if not api_key:
                raise ValueError("OPENAI_API_KEY is not configured.")
            base_url = (settings.OPENAI_API_BASE or "https://api.openai.com/v1").rstrip(
                "/"
            )
            model_name = settings.INGEST_LLM_MODEL_NAME or settings.LLM_MODEL_NAME
            base_payload = {
                "model": model_name,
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
                return parsed, model_name, in_tok, out_tok

        if provider == "anthropic":
            model_name = settings.INGEST_LLM_MODEL_NAME or settings.LLM_MODEL_NAME
            raw_text, in_tok, out_tok = await call_anthropic_messages(
                model=model_name,
                system_prompt=(
                    f"{system_prompt}\n\n"
                    "Respond ONLY with a single valid JSON object. "
                    "Do not wrap it in markdown or add commentary."
                ),
                user_content=user_prompt,
                max_tokens=16000,
                timeout=timeout,
                temperature=settings.LLM_TEMPERATURE,
            )
            parsed = json.loads(_strip_json_fences(raw_text))
            if not isinstance(parsed, dict):
                raise ValueError(
                    "Anthropic curriculum ingest output was not a JSON object."
                )
            return (
                parsed,
                model_name,
                in_tok or TokenCounter.count_tokens(f"{system_prompt}\n{user_prompt}"),
                out_tok or TokenCounter.count_tokens(raw_text),
            )

        raise ValueError(f"Unsupported LLM_PROVIDER for curriculum ingest: {provider}")


async def call_curriculum_ingestor_llm(
    *,
    system_prompt: str,
    user_prompt: str,
    request: CurriculumIngestRequest,
    extracted_documents: list[dict[str, Any]],
) -> tuple[dict[str, Any], str, int, int]:
    """Invoke ZDR LLM (or offline mock) to structure extracted curriculum sources."""
    use_mock = request.use_mock or settings.LLM_PROVIDER.lower() == "mock"
    if use_mock:
        _, _, in_tok, _ = await _invoke_ingest_llm_json(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            use_mock=True,
        )
        mock_seed = generate_mock_curriculum_seed(request, extracted_documents)
        out_tok = TokenCounter.count_tokens(json.dumps(mock_seed, ensure_ascii=False))
        return mock_seed, "mock", in_tok, out_tok

    return await _invoke_ingest_llm_json(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        use_mock=False,
    )


async def extract_and_chunk_node(
    state: CurriculumIngestorGraphState,
) -> dict[str, Any]:
    """Node 1: Extract, sanitize PII, and apply unit-level map-reduce when >45k chars."""
    request = CurriculumIngestRequest.model_validate(state["request"])
    batch = DocumentExtractor.extract_batch(request.documents)
    serialized = serialize_extracted_batch_for_state(batch)
    extracted_docs: list[dict[str, Any]] = serialized["extracted_documents"]

    total_chars = batch.summary.total_chars
    use_mock = request.use_mock or settings.LLM_PROVIDER.lower() == "mock"

    in_tokens = int(state.get("input_tokens", 0))
    out_tokens = int(state.get("output_tokens", 0))
    cost_usd = float(state.get("estimated_cost_usd", 0.0))
    cost_eur = float(state.get("estimated_cost_eur", 0.0))

    used_map_reduce = total_chars > MAP_REDUCE_CHAR_THRESHOLD
    chunk_count = 1

    if not used_map_reduce:
        blocks = [
            (
                f"=== FILE: {doc['filename']} (role={doc['doc_role']}, "
                f"pages={doc['page_count']}) ===\n{doc['clean_text']}"
            )
            for doc in extracted_docs
        ]
        indexed_context = "\n\n".join(blocks)
    else:
        chunks: list[str] = []
        for doc in extracted_docs:
            header = (
                f"=== FILE: {doc['filename']} (role={doc['doc_role']}, "
                f"pages={doc['page_count']}) ==="
            )
            chunks.extend(
                _split_document_into_chunks(header, str(doc.get("clean_text", "")))
            )
        chunk_count = len(chunks)

        if use_mock:
            indexed_context = _deterministic_compact_index(extracted_docs)
        else:
            # Map-reduce per unit/section chunk with ZDR LLM
            map_system = build_chunk_map_system_prompt()
            mapped_sections: list[dict[str, Any]] = []
            for idx, chunk in enumerate(chunks, start=1):
                try:
                    mapped, model_used, c_in, c_out = await _invoke_ingest_llm_json(
                        system_prompt=map_system,
                        user_prompt=f"CHUNK {idx}/{chunk_count}:\n{chunk}",
                        use_mock=False,
                    )
                    in_tokens += c_in
                    out_tokens += c_out
                    c_usd = TokenCounter.calculate_cost_usd(c_in, c_out, model_used)
                    cost_usd = round(cost_usd + c_usd, 6)
                    cost_eur = round(cost_eur + TokenCounter.usd_to_eur(c_usd), 6)
                    mapped_sections.append(mapped)
                except Exception as exc:
                    logger.warning(
                        "Map-reduce chunk %d/%d failed (%s); falling back to compact excerpt.",
                        idx,
                        chunk_count,
                        exc,
                    )
                    mapped_sections.append({"chunk_excerpt": chunk[:4000]})

            indexed_context = json.dumps(
                {"mapped_curriculum_chunks": mapped_sections},
                ensure_ascii=False,
                indent=2,
            )

    logger.info(
        "Curriculum extraction finished: profile=%s files=%d pages=%d chars=%d "
        "pii_redacted=%d map_reduce=%s chunks=%d",
        request.profile.code,
        batch.summary.total_files,
        batch.summary.total_pages,
        total_chars,
        batch.summary.total_pii_redacted,
        used_map_reduce,
        chunk_count,
    )

    return {
        **serialized,
        "prompt_version": PROMPT_VERSION,
        "indexed_source_context": indexed_context,
        "chunk_count": chunk_count,
        "used_map_reduce": used_map_reduce,
        "retry_count": int(state.get("retry_count", 0)),
        "validation_errors": [],
        "validation_passed": False,
        "input_tokens": in_tokens,
        "output_tokens": out_tokens,
        "total_tokens": in_tokens + out_tokens,
        "estimated_cost_usd": cost_usd,
        "estimated_cost_eur": cost_eur,
        "zdr_enforced": settings.ENFORCE_ZDR,
    }


async def generate_structure_node(
    state: CurriculumIngestorGraphState,
) -> dict[str, Any]:
    """Node 2: Invoke ZDR LLM (INGEST_LLM_MODEL_NAME) to build CurriculumSeedSchema JSON."""
    request = CurriculumIngestRequest.model_validate(state["request"])
    retry_count = int(state.get("retry_count", 0))
    prior_errors = list(state.get("validation_errors", []))
    indexed_context = str(state.get("indexed_source_context", ""))
    extracted_docs = list(state.get("extracted_documents", []))

    system_prompt = build_curriculum_system_prompt()
    user_prompt = build_curriculum_user_prompt(
        request=request,
        indexed_source_context=indexed_context,
        retry_feedback=prior_errors if retry_count > 0 and prior_errors else None,
    )

    prev_in = int(state.get("input_tokens", 0))
    prev_out = int(state.get("output_tokens", 0))
    prev_usd = float(state.get("estimated_cost_usd", 0.0))
    prev_eur = float(state.get("estimated_cost_eur", 0.0))

    try:
        raw_seed, model_used, in_tok, out_tok = await call_curriculum_ingestor_llm(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            request=request,
            extracted_documents=extracted_docs,
        )
    except Exception as exc:
        err_msg = f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__
        logger.warning(
            "Curriculum ingestor LLM failed on attempt %d: %s",
            retry_count + 1,
            err_msg,
        )
        return {
            "draft_seed": None,
            "model_used": settings.INGEST_LLM_MODEL_NAME,
            "validation_errors": [f"LLM invocation error: {err_msg}"],
            "validation_passed": False,
        }

    attempt_usd = TokenCounter.calculate_cost_usd(in_tok, out_tok, model_used)
    attempt_eur = TokenCounter.usd_to_eur(attempt_usd)
    total_in = prev_in + in_tok
    total_out = prev_out + out_tok
    total_usd = round(prev_usd + attempt_usd, 6)
    total_eur = round(prev_eur + attempt_eur, 6)

    return {
        "draft_seed": raw_seed,
        "model_used": model_used,
        "input_tokens": total_in,
        "output_tokens": total_out,
        "total_tokens": total_in + total_out,
        "estimated_cost_usd": total_usd,
        "estimated_cost_eur": total_eur,
        "zdr_enforced": settings.ENFORCE_ZDR,
    }


async def validate_contract_node(
    state: CurriculumIngestorGraphState,
) -> dict[str, Any]:
    """Node 3: Pure-Python validation against CurriculumSeedSchema v1.0."""
    request = CurriculumIngestRequest.model_validate(state["request"])
    retry_count = int(state.get("retry_count", 0))
    draft_seed = state.get("draft_seed")

    if draft_seed is None:
        errors = list(state.get("validation_errors", [])) or [
            "Generated draft_seed is empty or missing."
        ]
        return {
            "validation_passed": False,
            "validation_errors": errors,
            "retry_count": retry_count + 1,
            "final_seed": None,
        }

    validated, errors = validate_curriculum_contract(draft_seed, request)
    if errors or validated is None:
        logger.warning(
            "Curriculum contract validation failed (attempt=%d, error_count=%d): %s",
            retry_count + 1,
            len(errors),
            "; ".join(errors[:5]),
        )
        return {
            "validation_passed": False,
            "validation_errors": errors,
            "retry_count": retry_count + 1,
            "final_seed": None,
        }

    return {
        "validation_passed": True,
        "validation_errors": [],
        "final_seed": validated.model_dump(mode="json"),
    }


async def pedagogical_audit_node(
    state: CurriculumIngestorGraphState,
) -> dict[str, Any]:
    """Node 4: Non-blocking British English, PII, examples & structure audit."""
    from app.schemas.curriculum_ingest import CurriculumSeedSchema

    final_seed_raw = state.get("final_seed")
    extraction_warnings = list(state.get("extraction_warnings", []))
    if not final_seed_raw:
        return {"audit_warnings": extraction_warnings}

    seed = CurriculumSeedSchema.model_validate(final_seed_raw)
    warnings = audit_curriculum_pedagogy(seed, extraction_warnings)
    return {"audit_warnings": warnings}
