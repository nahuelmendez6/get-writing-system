"""Curriculum-aware deterministic mock generator for offline dev & testing.

Produces 100% schema-valid, British English, band-differentiated homework packs
strictly grounded in the requested ``weekly_items`` and ``srs_review_items``
without incurring any external LLM cost (€0 offline execution).
"""

from typing import Any

from app.graphs.homework_generator.guardrails import (
    get_age_length_limits,
    normalize_prompt_text,
)
from app.graphs.homework_generator.prompts import PROMPT_VERSION
from app.schemas.homework import (
    CurriculumItemPromptContext,
    HomeworkArchetype,
    HomeworkGenerationRequest,
)

_POSITIVE_FEEDBACK_POOL: tuple[str, ...] = (
    "Brilliant work! You spotted the right English form.",
    "Well done! That sounds just like natural British English.",
    "Super effort! Keep going!",
    "Lovely job! You remembered what we practised in class.",
    "Fantastic! You nailed that challenge.",
    "Great thinking! You are getting stronger every day.",
    "Spot on! Wonderful accuracy.",
    "Awesome work! You worked that out carefully.",
    "Top effort! Every practice step counts.",
    "Clever work! Ready for the next one?",
)

_HINTS_BY_BAND: dict[str, str] = {
    "support": "Take your time! Look closely at the clue words and try the best match.",
    "core": "Remember the rule we practised in class and check the sentence carefully.",
    "plus": "Check both the meaning and the exact grammar pattern before you confirm.",
}

_HINTS_BY_BAND_ES: dict[str, str] = {
    "support": "Tómate tu tiempo: fíjate bien en las palabras clave de la frase antes de responder.",
    "core": "Recuerda la regla que practicamos en clase y lee toda la frase con atención.",
    "plus": "Comprueba tanto el significado como la estructura exacta antes de confirmar.",
}

_INSTRUCTION_ES_BY_ARCHETYPE: dict[str, str] = {
    "multiple_choice": "Lee bien la frase y elige la opción correcta.",
    "dialogue_response": "Lee lo que dice el personaje y elige la mejor respuesta.",
    "fill_blank_bank": "Completa el hueco con la palabra adecuada.",
    "word_unscramble": "Ordena las palabras tocándolas una a una para formar la frase.",
    "bucket_sort": "Clasifica cada tarjeta en la caja que le corresponde.",
    "short_text_cloze": "Lee el texto con calma y completa los huecos numerados.",
    "phonics_sound_match": "Escucha el sonido y elige la palabra que coincide.",
}


def _resolve_hint_and_explanation(
    *,
    request: HomeworkGenerationRequest,
    item: CurriculumItemPromptContext,
    archetype: str,
    raw_hint: str | None = None,
) -> tuple[str, str, str | None]:
    band = request.difficulty_band
    hint_lang = getattr(request.profile, "hint_language", "en")
    use_es = hint_lang == "es"
    hint = (
        (raw_hint or "").strip()
        if (raw_hint and not use_es)
        else (_HINTS_BY_BAND_ES[band] if use_es else _HINTS_BY_BAND[band])
    )
    if use_es:
        explanation = (
            f"Recuerda la clave de '{item.title}': revisa con calma la regla "
            "para no confundirla con las trampas habituales."
        )
        instruction_es = _INSTRUCTION_ES_BY_ARCHETYPE.get(archetype)
    else:
        explanation = (
            f"Check the key rule for '{item.title}' and compare it with the "
            "context in the sentence."
        )
        instruction_es = None
    return hint, explanation, instruction_es


def _trim_prompt(text: str, max_len: int) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 3].rstrip() + "..."


def _plan_item_sequence(
    request: HomeworkGenerationRequest,
) -> list[CurriculumItemPromptContext]:
    """Allocate exact exercise slots respecting ~70/30 daily mix and Friday quiz coverage."""
    count = request.exercise_count
    weekly = list(request.weekly_items)
    srs = [
        item
        for item in request.srs_review_items
        if item.code not in {w.code for w in weekly}
    ]

    if request.pack_type == "friday_quiz" or not srs:
        return [weekly[i % len(weekly)] for i in range(count)]

    # Daily pack with SRS items: ~70% weekly focus + ~30% SRS review
    srs_slots = max(1, round(count * 0.30)) if count >= 2 else 0
    if srs_slots >= count:
        srs_slots = count - 1
    weekly_slots = count - srs_slots

    weekly_seq = [weekly[i % len(weekly)] for i in range(weekly_slots)]
    srs_seq = [srs[i % len(srs)] for i in range(srs_slots)]

    # Interleave so recall/SRS starts smoothly and blends with weekly focus
    combined: list[CurriculumItemPromptContext] = []
    w_idx = 0
    s_idx = 0
    for pos in range(count):
        if s_idx < len(srs_seq) and (pos == 0 or (pos % 3 == 0 and w_idx < len(weekly_seq))):
            combined.append(srs_seq[s_idx])
            s_idx += 1
        elif w_idx < len(weekly_seq):
            combined.append(weekly_seq[w_idx])
            w_idx += 1
        elif s_idx < len(srs_seq):
            combined.append(srs_seq[s_idx])
            s_idx += 1
    return combined


def _extract_vocab_words(item: CurriculumItemPromptContext) -> list[str]:
    vocab = item.target_content.get("vocabulary")
    if isinstance(vocab, list):
        cleaned = [str(v).strip() for v in vocab if str(v).strip()]
        if cleaned:
            return cleaned
    return [item.title.split(":")[0].strip()[:30] or "English"]


def _extract_structures(item: CurriculumItemPromptContext) -> list[str]:
    structures = item.target_content.get("structures")
    if isinstance(structures, list):
        cleaned = [str(s).strip() for s in structures if str(s).strip()]
        if cleaned:
            return cleaned
    return [f"We practise {item.title.lower()} in class."]


def _unique_prompt(
    base_prompt: str,
    slot_num: int,
    avoid_normalized: set[str],
    used_prompts: set[str],
    max_len: int,
) -> str:
    candidate = _trim_prompt(base_prompt, max_len)
    norm = normalize_prompt_text(candidate)
    if norm not in avoid_normalized and norm not in used_prompts:
        used_prompts.add(norm)
        return candidate

    variations = (
        f"Question {slot_num}: {base_prompt}",
        f"Challenge {slot_num}: {base_prompt}",
        f"Practice {slot_num} — {base_prompt}",
        f"Step {slot_num}: {base_prompt}",
    )
    for var in variations:
        trimmed = _trim_prompt(var, max_len)
        v_norm = normalize_prompt_text(trimmed)
        if v_norm not in avoid_normalized and v_norm not in used_prompts:
            used_prompts.add(v_norm)
            return trimmed

    fallback = _trim_prompt(f"Task {slot_num}: {base_prompt}", max_len)
    used_prompts.add(normalize_prompt_text(fallback))
    return fallback


def _adapt_few_shot_example(
    example: dict[str, Any],
    item: CurriculumItemPromptContext,
    slot_num: int,
    request: HomeworkGenerationRequest,
    avoid_normalized: set[str],
    used_prompts: set[str],
    max_prompt_len: int,
    max_cloze_len: int,
) -> dict[str, Any] | None:
    """Adapt an item's few_shot_example into a band-compliant closed-archetype exercise."""
    archetype = str(example.get("archetype", "")).strip()
    allowed = {a.value for a in request.profile.allowed_archetypes}
    if archetype not in allowed:
        return None

    band = request.difficulty_band
    effective_prompt_limit = (
        max_cloze_len if archetype == "short_text_cloze" else max_prompt_len
    )
    raw_prompt = str(example.get("prompt", "")).strip() or f"Practise {item.title}."
    prompt = _unique_prompt(
        raw_prompt,
        slot_num=slot_num,
        avoid_normalized=avoid_normalized,
        used_prompts=used_prompts,
        max_len=effective_prompt_limit,
    )
    hint, explanation, instruction_es = _resolve_hint_and_explanation(
        request=request,
        item=item,
        archetype=archetype,
        raw_hint=str(example.get("hint", "")).strip() or None,
    )
    feedback = _POSITIVE_FEEDBACK_POOL[(slot_num - 1) % len(_POSITIVE_FEEDBACK_POOL)]

    base: dict[str, Any] = {
        "exercise_id": f"ex-{slot_num}",
        "curriculum_item_code": item.code,
        "difficulty_band": band,
        "prompt": prompt,
        "hint": hint,
        "explanation": explanation,
        "instruction_es": instruction_es,
        "positive_feedback": feedback,
        "audio_text": None,
        "archetype": archetype,
    }

    if archetype == "multiple_choice":
        options = [str(o).strip() for o in example.get("options", []) if str(o).strip()]
        correct_idx = int(example.get("correct_option_index", 0))
        if len(options) < 2 or correct_idx >= len(options):
            return None
        if band == "support" and len(options) > 3:
            correct_val = options[correct_idx]
            others = [o for i, o in enumerate(options) if i != correct_idx][:2]
            options = [correct_val, *others]
            correct_idx = 0
        return {**base, "options": options, "correct_option_index": correct_idx}

    if archetype == "dialogue_response":
        speaker_name = str(example.get("speaker_name", "Friend")).strip()
        speaker_line = str(example.get("speaker_line", "")).strip()
        options = [str(o).strip() for o in example.get("options", []) if str(o).strip()]
        correct_idx = int(example.get("correct_option_index", 0))
        if not speaker_line or len(options) < 2 or len(options) > 3 or correct_idx >= len(options):
            return None
        return {
            **base,
            "speaker_name": speaker_name,
            "speaker_line": speaker_line,
            "options": options,
            "correct_option_index": correct_idx,
        }

    if archetype == "fill_blank_bank":
        sentence_template = str(example.get("sentence_template", "")).strip()
        word_bank = [str(w).strip() for w in example.get("word_bank", []) if str(w).strip()]
        accepted = [str(a).strip() for a in example.get("accepted_answers", []) if str(a).strip()]
        if "___" not in sentence_template or not accepted:
            return None
        allow_free_typing = bool(example.get("allow_free_typing", False))
        if band in {"support", "core"}:
            allow_free_typing = False
        if not allow_free_typing and len(word_bank) < 2:
            return None
        return {
            **base,
            "sentence_template": sentence_template,
            "word_bank": word_bank,
            "accepted_answers": accepted,
            "allow_free_typing": allow_free_typing,
        }

    if archetype == "word_unscramble":
        tokens = [str(t).strip() for t in example.get("scrambled_tokens", []) if str(t).strip()]
        accepted = [str(s).strip() for s in example.get("accepted_sentences", []) if str(s).strip()]
        if len(tokens) < 2 or not accepted:
            return None
        if band == "support" and len(tokens) > 8:
            return None
        return {
            **base,
            "scrambled_tokens": tokens,
            "accepted_sentences": accepted,
        }

    if archetype == "bucket_sort":
        label_a = str(example.get("bucket_a_label", "")).strip()
        label_b = str(example.get("bucket_b_label", "")).strip()
        items = example.get("items", [])
        if not label_a or not label_b or not isinstance(items, list) or not (3 <= len(items) <= 6):
            return None
        return {
            **base,
            "bucket_a_label": label_a,
            "bucket_b_label": label_b,
            "items": [
                {
                    "text": str(it["text"]).strip(),
                    "correct_bucket": str(it["correct_bucket"]).strip(),
                }
                for it in items
            ],
        }

    if archetype == "short_text_cloze":
        text = str(example.get("text", "")).strip()
        gaps = example.get("gaps", [])
        if not text or not isinstance(gaps, list) or not gaps:
            return None
        adapted_gaps: list[dict[str, Any]] = []
        for g in gaps:
            g_opts = g.get("options")
            if band == "support" and g_opts is None:
                return None
            adapted_gaps.append(
                {
                    "gap_number": int(g["gap_number"]),
                    "options": [str(o).strip() for o in g_opts] if g_opts is not None else None,
                    "accepted_answers": [str(a).strip() for a in g["accepted_answers"]],
                    "max_words": int(g.get("max_words", 3)),
                }
            )
        return {**base, "text": text, "gaps": adapted_gaps}

    if archetype == "phonics_sound_match":
        phoneme = str(example.get("target_phoneme", "/ʃ/")).strip()
        audio_key = str(example.get("audio_asset_key", "phonics/en-gb/sh.mp3")).strip()
        options = [str(o).strip() for o in example.get("options", []) if str(o).strip()]
        correct_idx = int(example.get("correct_option_index", 0))
        if len(options) < 2 or correct_idx >= len(options):
            return None
        return {
            **base,
            "target_phoneme": phoneme,
            "audio_asset_key": audio_key,
            "options": options,
            "correct_option_index": correct_idx,
        }

    return None


def _synthesize_exercise(
    archetype: HomeworkArchetype,
    item: CurriculumItemPromptContext,
    slot_num: int,
    request: HomeworkGenerationRequest,
    avoid_normalized: set[str],
    used_prompts: set[str],
    max_prompt_len: int,
) -> dict[str, Any]:
    """Synthesize a clean, valid British English exercise grounded in item target_content."""
    band = request.difficulty_band
    vocab = _extract_vocab_words(item)
    structures = _extract_structures(item)
    focus_word = vocab[(slot_num - 1) % len(vocab)]
    feedback = _POSITIVE_FEEDBACK_POOL[(slot_num - 1) % len(_POSITIVE_FEEDBACK_POOL)]
    hint, explanation, instruction_es = _resolve_hint_and_explanation(
        request=request,
        item=item,
        archetype=archetype.value,
    )

    base: dict[str, Any] = {
        "exercise_id": f"ex-{slot_num}",
        "curriculum_item_code": item.code,
        "difficulty_band": band,
        "hint": hint,
        "explanation": explanation,
        "instruction_es": instruction_es,
        "positive_feedback": feedback,
        "audio_text": None,
    }

    if archetype == HomeworkArchetype.MULTIPLE_CHOICE:
        distractors = [w for w in vocab if w.lower() != focus_word.lower()]
        fallback_distractors = ["Monday", "bicycle", "umbrella", "biscuits"]
        for fb in fallback_distractors:
            if fb.lower() != focus_word.lower() and fb not in distractors:
                distractors.append(fb)
        band_cfg = request.profile.band_defaults.get(band, {})
        max_opts = (
            int(band_cfg.get("max_options", 4))
            if isinstance(band_cfg, dict)
            else 4
        )
        option_count = max(2, min(4, max_opts))
        options = [focus_word, *distractors[: option_count - 1]]
        prompt = _unique_prompt(
            f"Choose the best word from '{item.title}' to complete challenge {slot_num}: We are practising '{focus_word}'.",
            slot_num=slot_num,
            avoid_normalized=avoid_normalized,
            used_prompts=used_prompts,
            max_len=max_prompt_len,
        )
        return {
            **base,
            "archetype": "multiple_choice",
            "prompt": prompt,
            "options": options,
            "correct_option_index": 0,
        }

    if archetype == HomeworkArchetype.DIALOGUE_RESPONSE:
        prompt = _unique_prompt(
            f"Read the dialogue about {item.title} and pick the best reply.",
            slot_num=slot_num,
            avoid_normalized=avoid_normalized,
            used_prompts=used_prompts,
            max_len=max_prompt_len,
        )
        return {
            **base,
            "archetype": "dialogue_response",
            "prompt": prompt,
            "speaker_name": "Classmate",
            "speaker_line": f"Can you help me practise {focus_word} today?",
            "options": [
                "Yes, of course! Let's practise together.",
                "Yesterday at the library.",
                "Because it is raining blue.",
            ],
            "correct_option_index": 0,
        }

    if archetype == HomeworkArchetype.FILL_BLANK_BANK:
        distractors = [w for w in vocab if w.lower() != focus_word.lower()]
        for fb in ("always", "sometimes", "never"):
            if fb.lower() != focus_word.lower() and fb not in distractors:
                distractors.append(fb)
        word_bank = [focus_word, *distractors[:2]]
        allow_typing = band == "plus" and bool(
            request.profile.band_defaults.get("plus", {}).get("allow_free_typing", True)
        )
        prompt = _unique_prompt(
            f"Complete the sentence for {item.title}.",
            slot_num=slot_num,
            avoid_normalized=avoid_normalized,
            used_prompts=used_prompts,
            max_len=max_prompt_len,
        )
        return {
            **base,
            "archetype": "fill_blank_bank",
            "prompt": prompt,
            "sentence_template": f"In our lesson {slot_num}, we use the key expression ___.",
            "word_bank": word_bank,
            "accepted_answers": [focus_word],
            "allow_free_typing": allow_typing,
        }

    if archetype == HomeworkArchetype.WORD_UNSCRAMBLE:
        source_sentence = structures[(slot_num - 1) % len(structures)]
        raw_words = source_sentence.split()
        # Keep token count compact (3-6 tokens) for primary learners
        if len(raw_words) < 3 or len(raw_words) > 7:
            target_sentence = f"We practise {focus_word} every week."
            tokens = ["every", "week.", focus_word, "We", "practise"]
        else:
            target_sentence = source_sentence
            tokens = list(reversed(raw_words))
        prompt = _unique_prompt(
            f"Put the words in the right order ({item.title}).",
            slot_num=slot_num,
            avoid_normalized=avoid_normalized,
            used_prompts=used_prompts,
            max_len=max_prompt_len,
        )
        return {
            **base,
            "archetype": "word_unscramble",
            "prompt": prompt,
            "scrambled_tokens": tokens,
            "accepted_sentences": [target_sentence],
        }

    if archetype == HomeworkArchetype.BUCKET_SORT:
        prompt = _unique_prompt(
            f"Sort each card into the right box for {item.title}.",
            slot_num=slot_num,
            avoid_normalized=avoid_normalized,
            used_prompts=used_prompts,
            max_len=max_prompt_len,
        )
        return {
            **base,
            "archetype": "bucket_sort",
            "prompt": prompt,
            "bucket_a_label": "School & Class",
            "bucket_b_label": "Free Time & Home",
            "items": [
                {"text": f"practise {focus_word} in class", "correct_bucket": "A"},
                {"text": "read a comic at home", "correct_bucket": "B"},
                {"text": "check the class timetable", "correct_bucket": "A"},
                {"text": "play football in the park", "correct_bucket": "B"},
            ],
        }

    if archetype == HomeworkArchetype.SHORT_TEXT_CLOZE:
        prompt = _unique_prompt(
            f"Read the short story and complete the gaps ({item.title}).",
            slot_num=slot_num,
            avoid_normalized=avoid_normalized,
            used_prompts=used_prompts,
            max_len=max_prompt_len,
        )
        gap2_options: list[str] | None = (
            None if band == "plus" else ["happy", "hungry", "sleepy"]
        )
        return {
            **base,
            "archetype": "short_text_cloze",
            "prompt": prompt,
            "text": (
                f"On Tuesday morning, the class practised {focus_word} [1] the classroom. "
                "Everyone felt [2] after finishing the game."
            ),
            "gaps": [
                {
                    "gap_number": 1,
                    "options": ["in", "on", "under"],
                    "accepted_answers": ["in"],
                    "max_words": 3,
                },
                {
                    "gap_number": 2,
                    "options": gap2_options,
                    "accepted_answers": ["happy"],
                    "max_words": 3,
                },
            ],
        }

    # PHONICS_SOUND_MATCH
    prompt = _unique_prompt(
        f"Listen to the sound and pick the matching word ({item.title}).",
        slot_num=slot_num,
        avoid_normalized=avoid_normalized,
        used_prompts=used_prompts,
        max_len=max_prompt_len,
    )
    return {
        **base,
        "archetype": "phonics_sound_match",
        "prompt": prompt,
        "target_phoneme": "/ʃ/",
        "audio_asset_key": "phonics/en-gb/sh.mp3",
        "options": ["ship", "cat", "dog"],
        "correct_option_index": 0,
    }


def _band_priority(example_band: str, target_band: str) -> int:
    """Order few-shot examples preferring exact band match, then closest adjacent band."""
    if example_band == target_band:
        return 0
    order = {"support": 0, "core": 1, "plus": 2}
    if example_band in order and target_band in order:
        return abs(order[example_band] - order[target_band])
    return 3


def generate_mock_homework_pack(
    request: HomeworkGenerationRequest,
    sanitized_previous_prompts: list[str],
) -> dict[str, Any]:
    """Build a complete, curriculum-faithful mock HomeworkPackOutput dict."""
    item_sequence = _plan_item_sequence(request)
    allowed_archetypes = list(request.profile.allowed_archetypes)
    max_prompt_len, max_cloze_len = get_age_length_limits(request.profile.age_max)

    avoid_normalized = {
        normalize_prompt_text(p)
        for p in sanitized_previous_prompts
        if normalize_prompt_text(p)
    }
    used_prompts: set[str] = set()
    used_example_keys: set[tuple[str, int]] = set()
    exercises: list[dict[str, Any]] = []

    for idx, item in enumerate(item_sequence):
        slot_num = idx + 1
        built: dict[str, Any] | None = None

        # Prioritize few_shot_examples matching the requested difficulty_band first
        indexed_examples = sorted(
            enumerate(item.few_shot_examples),
            key=lambda pair: _band_priority(
                str(pair[1].get("band", "")) if isinstance(pair[1], dict) else "",
                request.difficulty_band,
            ),
        )
        for ex_idx, raw_example in indexed_examples:
            if (item.code, ex_idx) in used_example_keys or not isinstance(raw_example, dict):
                continue
            candidate = _adapt_few_shot_example(
                example=raw_example,
                item=item,
                slot_num=slot_num,
                request=request,
                avoid_normalized=avoid_normalized,
                used_prompts=used_prompts,
                max_prompt_len=max_prompt_len,
                max_cloze_len=max_cloze_len,
            )
            if candidate is not None:
                used_example_keys.add((item.code, ex_idx))
                built = candidate
                break

        if built is None:
            archetype = allowed_archetypes[idx % len(allowed_archetypes)]
            built = _synthesize_exercise(
                archetype=archetype,
                item=item,
                slot_num=slot_num,
                request=request,
                avoid_normalized=avoid_normalized,
                used_prompts=used_prompts,
                max_prompt_len=max_prompt_len,
            )

        exercises.append(built)

    pack_label = "Friday Mini-Quiz" if request.pack_type == "friday_quiz" else "Daily Practice"
    estimated_minutes = max(
        3,
        min(
            request.profile.session_minutes_target,
            round(request.exercise_count * 1.2),
        ),
    )

    return {
        "pack_title": f"{request.profile.code.replace('_', ' ')} — {pack_label}",
        "estimated_minutes": estimated_minutes,
        "exercises": exercises,
        "model_used": "mock-homework-generator",
        "prompt_version": PROMPT_VERSION,
        "token_usage": {
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0,
            "estimated_cost_eur": 0.0,
            "estimated_cost_usd": 0.0,
        },
    }
