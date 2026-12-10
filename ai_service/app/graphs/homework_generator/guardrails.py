"""Deterministic validation and pedagogical guardrails for homework_generator_graph.

Separates pure structural/syllabus validation (Node 3: deterministic_validator)
from child-safety, British English, Cambridge Movers traps, and band
differentiation checks (Node 4: pedagogical_guardrail).
"""

import re
from typing import Any

from pydantic import ValidationError

from app.core.sanitizer import PIISanitizer
from app.schemas.homework import (
    BucketSortExercise,
    DialogueResponseExercise,
    ExerciseUnion,
    FillBlankBankExercise,
    HomeworkGenerationRequest,
    HomeworkPackOutput,
    MultipleChoiceExercise,
    PhonicsSoundMatchExercise,
    ShortTextClozeExercise,
    WordUnscrambleExercise,
)

# Forbidden Americanisms for British English curricula (word-boundary matches)
AMERICANISM_REPLACEMENTS: dict[str, str] = {
    "math": "maths",
    "candy": "sweets",
    "cookies": "biscuits",
    "color": "colour",
    "colors": "colours",
    "favorite": "favourite",
    "favorites": "favourites",
    "garbage": "rubbish",
    "trash": "rubbish",
    "center": "centre",
    "centers": "centres",
    "mom": "mum",
    "soccer": "football",
    "vacation": "holiday",
    "sneakers": "trainers",
    "eraser": "rubber",
    "apartment": "flat",
    "elevator": "lift",
    "sidewalk": "pavement",
}

AMERICANISM_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (term, re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE), british)
    for term, british in AMERICANISM_REPLACEMENTS.items()
]

# Child-safety blocklist (never allowed in exercises for minors)
UNSAFE_CHILD_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        label,
        re.compile(pattern, re.IGNORECASE),
    )
    for label, pattern in [
        ("violence/weapons", r"\b(?:murder|suicide|kill yourself|gunshot|terrorist|bloodshed|stabbing)\b"),
        ("substances", r"\b(?:cocaine|heroin|marijuana|vodka|whiskey|drunk|cigarette|vaping)\b"),
        ("profanity", r"\b(?:damn|crap|shit|fuck|bitch|bastard|asshole)\b"),
        ("adult_content", r"\b(?:porn|naked|sexual|dating app)\b"),
    ]
]

# Free-chat or PII-solicitation patterns (Principle 1.4 & 1.5)
FREE_CHAT_OR_PII_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b(?:chat with me|let's chat|ask me anything|free chat)\b", re.IGNORECASE),
    re.compile(
        r"\b(?:tell me your (?:full name|surname|address|email|phone)|send your email|share your phone)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:write an essay|write a long paragraph)\b", re.IGNORECASE),
]

# Discouraging / shaming language prohibited in hints and feedback
NEGATIVE_TONE_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"\b(?:stupid|idiot|dumb|lazy|terrible|horrible|useless|awful|bad job|you failed|wrong again|pathetic)\b",
        re.IGNORECASE,
    ),
]

# Internal learning band labels that must NEVER leak to students/families
BAND_LEAK_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"\b(?:support band|core band|plus band|learning_band|learning band|band:\s*(?:support|core|plus)|low ability|high ability|remedial group)\b",
        re.IGNORECASE,
    ),
]

# Pedagogical trap patterns: mustn't (prohibition) vs don't have to (no obligation)
PROHIBITION_CUES = re.compile(
    r"\b(?:not allowed|forbidden|prohibited|against the rules|banned|strictly forbidden)\b",
    re.IGNORECASE,
)
NO_OBLIGATION_CUES = re.compile(
    r"\b(?:not necessary|optional|no need|you can choose|don't need to|doesn't need to)\b",
    re.IGNORECASE,
)
MUSTNT_EXPR = re.compile(r"\b(?:mustn't|must not)\b", re.IGNORECASE)
DONT_HAVE_TO_EXPR = re.compile(
    r"\b(?:don't have to|do not have to|doesn't have to|does not have to)\b",
    re.IGNORECASE,
)

# Common GET 3 preposition trap in accepted answers ("in Monday" -> "on Monday")
WRONG_DAY_PREPOSITION = re.compile(
    r"\bin\s+(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
    re.IGNORECASE,
)


def normalize_prompt_text(text: str) -> str:
    """Normalize text for case- and punctuation-insensitive duplicate detection."""
    cleaned = re.sub(r"[^\w\s]", " ", text.lower())
    return " ".join(cleaned.split())


def get_age_length_limits(age_max: int) -> tuple[int, int]:
    """Return (max_prompt_chars, max_cloze_text_chars) tailored to learner age."""
    if age_max <= 7:
        return (140, 350)
    if age_max <= 10:
        return (240, 700)
    if age_max <= 13:
        return (350, 1000)
    return (550, 1600)


def _extract_effective_stem(exercise: ExerciseUnion) -> str:
    if isinstance(exercise, FillBlankBankExercise):
        return f"{exercise.prompt} {exercise.sentence_template}"
    if isinstance(exercise, DialogueResponseExercise):
        return f"{exercise.prompt} {exercise.speaker_name}: {exercise.speaker_line}"
    if isinstance(exercise, WordUnscrambleExercise):
        return f"{exercise.prompt} {' '.join(exercise.scrambled_tokens)}"
    if isinstance(exercise, BucketSortExercise):
        items_str = " ".join(item.text for item in exercise.items)
        return f"{exercise.prompt} {exercise.bucket_a_label} {exercise.bucket_b_label} {items_str}"
    if isinstance(exercise, ShortTextClozeExercise):
        return f"{exercise.prompt} {exercise.text}"
    if isinstance(exercise, PhonicsSoundMatchExercise):
        return f"{exercise.prompt} {exercise.target_phoneme} {' '.join(exercise.options)}"
    return f"{exercise.prompt} {' '.join(exercise.options)}"


def _collect_student_facing_strings(pack: HomeworkPackOutput) -> list[tuple[str, str]]:
    """Collect (field_label, text) pairs visible to the student for safety/tone checks."""
    entries: list[tuple[str, str]] = [("pack_title", pack.pack_title)]
    for ex in pack.exercises:
        prefix = ex.exercise_id
        entries.append((f"{prefix}.prompt", ex.prompt))
        entries.append((f"{prefix}.hint", ex.hint))
        if ex.explanation:
            entries.append((f"{prefix}.explanation", ex.explanation))
        if ex.instruction_es:
            entries.append((f"{prefix}.instruction_es", ex.instruction_es))
        entries.append((f"{prefix}.positive_feedback", ex.positive_feedback))
        if ex.audio_text:
            entries.append((f"{prefix}.audio_text", ex.audio_text))

        if isinstance(ex, MultipleChoiceExercise):
            for idx, opt in enumerate(ex.options):
                entries.append((f"{prefix}.options[{idx}]", opt))
        elif isinstance(ex, DialogueResponseExercise):
            entries.append((f"{prefix}.speaker_name", ex.speaker_name))
            entries.append((f"{prefix}.speaker_line", ex.speaker_line))
            for idx, opt in enumerate(ex.options):
                entries.append((f"{prefix}.options[{idx}]", opt))
        elif isinstance(ex, FillBlankBankExercise):
            entries.append((f"{prefix}.sentence_template", ex.sentence_template))
            for idx, word in enumerate(ex.word_bank):
                entries.append((f"{prefix}.word_bank[{idx}]", word))
            for idx, ans in enumerate(ex.accepted_answers):
                entries.append((f"{prefix}.accepted_answers[{idx}]", ans))
        elif isinstance(ex, WordUnscrambleExercise):
            entries.append((f"{prefix}.scrambled_tokens", " ".join(ex.scrambled_tokens)))
            for idx, sent in enumerate(ex.accepted_sentences):
                entries.append((f"{prefix}.accepted_sentences[{idx}]", sent))
        elif isinstance(ex, BucketSortExercise):
            entries.append((f"{prefix}.bucket_a_label", ex.bucket_a_label))
            entries.append((f"{prefix}.bucket_b_label", ex.bucket_b_label))
            for idx, item in enumerate(ex.items):
                entries.append((f"{prefix}.items[{idx}]", item.text))
        elif isinstance(ex, ShortTextClozeExercise):
            entries.append((f"{prefix}.text", ex.text))
            for gap in ex.gaps:
                if gap.options:
                    for idx, opt in enumerate(gap.options):
                        entries.append((f"{prefix}.gap[{gap.gap_number}].options[{idx}]", opt))
                for idx, ans in enumerate(gap.accepted_answers):
                    entries.append((f"{prefix}.gap[{gap.gap_number}].accepted[{idx}]", ans))
        elif isinstance(ex, PhonicsSoundMatchExercise):
            for idx, opt in enumerate(ex.options):
                entries.append((f"{prefix}.options[{idx}]", opt))
    return entries


def validate_deterministic_rules(
    draft_pack: dict[str, Any] | None,
    request: HomeworkGenerationRequest,
    sanitized_previous_prompts: list[str],
) -> tuple[HomeworkPackOutput | None, list[str]]:
    """Node 3 pure-Python validation against schema, syllabus, mix, duplicates, and age length."""
    if not draft_pack:
        return None, ["Generated draft_pack is empty or missing."]

    try:
        pack = HomeworkPackOutput.model_validate(draft_pack)
    except ValidationError as exc:
        schema_errors = [
            f"Schema validation error at {'.'.join(str(loc) for loc in err['loc'])}: {err['msg']}"
            for err in exc.errors()
        ]
        return None, schema_errors

    errors: list[str] = []

    # 1. Exact exercise_count check
    if len(pack.exercises) != request.exercise_count:
        errors.append(
            f"Expected exactly {request.exercise_count} exercises, got {len(pack.exercises)}."
        )

    # 2. Allowed curriculum_item_code, allowed_archetypes, and difficulty_band checks
    weekly_codes = {item.code for item in request.weekly_items}
    srs_codes = {item.code for item in request.srs_review_items}
    allowed_codes = weekly_codes | srs_codes
    allowed_archetypes = {a.value for a in request.profile.allowed_archetypes}

    max_prompt_chars, max_cloze_chars = get_age_length_limits(request.profile.age_max)
    avoid_normalized = {
        normalize_prompt_text(p)
        for p in sanitized_previous_prompts
        if normalize_prompt_text(p)
    }

    seen_stems: set[str] = set()
    weekly_hits = 0
    srs_only_hits = 0
    covered_weekly_codes: set[str] = set()

    for ex in pack.exercises:
        if ex.curriculum_item_code not in allowed_codes:
            errors.append(
                f"{ex.exercise_id}: curriculum_item_code '{ex.curriculum_item_code}' "
                "is not in the requested weekly_items or srs_review_items."
            )
        else:
            if ex.curriculum_item_code in weekly_codes:
                weekly_hits += 1
                covered_weekly_codes.add(ex.curriculum_item_code)
            elif ex.curriculum_item_code in srs_codes:
                srs_only_hits += 1

        if ex.archetype not in allowed_archetypes:
            errors.append(
                f"{ex.exercise_id}: archetype '{ex.archetype}' is not allowed for "
                f"profile '{request.profile.code}' (allowed: {sorted(allowed_archetypes)})."
            )

        if ex.difficulty_band != request.difficulty_band:
            errors.append(
                f"{ex.exercise_id}: difficulty_band '{ex.difficulty_band}' does not match "
                f"requested band '{request.difficulty_band}'."
            )

        # Prompt & reading length limits by learner age
        # ShortTextClozeExercise may carry a Movers Part 5 short reading passage in prompt
        prompt_limit = (
            max_cloze_chars
            if isinstance(ex, ShortTextClozeExercise)
            else max_prompt_chars
        )
        if len(ex.prompt) > prompt_limit:
            errors.append(
                f"{ex.exercise_id}: prompt length ({len(ex.prompt)} chars) exceeds "
                f"age-appropriate limit of {prompt_limit} chars for age_max={request.profile.age_max}."
            )
        if isinstance(ex, ShortTextClozeExercise) and len(ex.text) > max_cloze_chars:
            errors.append(
                f"{ex.exercise_id}: cloze text length ({len(ex.text)} chars) exceeds "
                f"age-appropriate limit of {max_cloze_chars} chars for age_max={request.profile.age_max}."
            )

        # Duplicate detection against previous_prompts_to_avoid and within pack
        norm_prompt = normalize_prompt_text(ex.prompt)
        norm_stem = normalize_prompt_text(_extract_effective_stem(ex))
        if norm_prompt in avoid_normalized or norm_stem in avoid_normalized:
            errors.append(
                f"{ex.exercise_id}: prompt duplicates an entry in previous_prompts_to_avoid."
            )
        if norm_stem in seen_stems:
            errors.append(
                f"{ex.exercise_id}: duplicate exercise question detected within the same pack."
            )
        seen_stems.add(norm_stem)

    # 3. Pedagogical mix verification
    if request.pack_type == "daily" and srs_codes and request.exercise_count >= 4:
        distinct_srs_codes = srs_codes - weekly_codes
        if distinct_srs_codes:
            if srs_only_hits < 1:
                errors.append(
                    "Daily pack with srs_review_items must include at least 1 exercise "
                    "targeting srs_review_items (~30% recycling mix)."
                )
            min_weekly = max(1, request.exercise_count // 2)
            if weekly_hits < min_weekly:
                errors.append(
                    f"Daily pack must dedicate at least {min_weekly} exercises (~70% target) "
                    f"to weekly_items, got {weekly_hits}."
                )

    if request.pack_type == "friday_quiz" and request.exercise_count >= len(weekly_codes):
        missing_weekly = sorted(weekly_codes - covered_weekly_codes)
        if missing_weekly:
            errors.append(
                f"Friday Mini-Quiz must cover all weekly_items; missing: {missing_weekly}."
            )

    # 4. Zero PII leakage audit in generated output
    for label, text in _collect_student_facing_strings(pack):
        sanitized = PIISanitizer.sanitize(text, force=True)
        # Ignore benign character greetings like "Hello Tom" inside dialogue_response
        # by rejecting only hard PII categories (EMAIL, PHONE, ID, ADDRESS, INSTITUTION)
        hard_pii = [
            r.category
            for r in sanitized.redactions
            if r.category in {"EMAIL", "PHONE", "ID", "ADDRESS", "INSTITUTION"}
        ]
        if hard_pii:
            errors.append(
                f"PII leakage detected in {label} (categories: {sorted(set(hard_pii))})."
            )

    return pack, errors


def _check_mustnt_vs_dont_have_to(exercise: ExerciseUnion) -> list[str]:
    """Detect confusion between mustn't (prohibition) and don't have to (not necessary)."""
    errors: list[str] = []

    if isinstance(exercise, MultipleChoiceExercise):
        context_text = exercise.prompt
        correct_opt = exercise.options[exercise.correct_option_index]
        if PROHIBITION_CUES.search(context_text) and DONT_HAVE_TO_EXPR.search(correct_opt):
            errors.append(
                f"{exercise.exercise_id}: pedagogical trap violation — prohibition context "
                "paired with 'don't have to' instead of 'mustn't'."
            )
        if NO_OBLIGATION_CUES.search(context_text) and MUSTNT_EXPR.search(correct_opt):
            errors.append(
                f"{exercise.exercise_id}: pedagogical trap violation — lack-of-obligation "
                "context paired with 'mustn't' instead of 'don't have to'."
            )

    elif isinstance(exercise, FillBlankBankExercise):
        context_text = f"{exercise.prompt} {exercise.sentence_template}"
        joined_answers = " ".join(exercise.accepted_answers)
        if PROHIBITION_CUES.search(context_text) and DONT_HAVE_TO_EXPR.search(joined_answers):
            errors.append(
                f"{exercise.exercise_id}: pedagogical trap violation — prohibition context "
                "accepted 'don't have to' instead of 'mustn't'."
            )
        if NO_OBLIGATION_CUES.search(context_text) and MUSTNT_EXPR.search(joined_answers):
            errors.append(
                f"{exercise.exercise_id}: pedagogical trap violation — lack-of-obligation "
                "context accepted 'mustn't' instead of 'don't have to'."
            )

    elif isinstance(exercise, BucketSortExercise):
        for bucket_name, label in (
            ("bucket_a_label", exercise.bucket_a_label),
            ("bucket_b_label", exercise.bucket_b_label),
        ):
            if PROHIBITION_CUES.search(label) and DONT_HAVE_TO_EXPR.search(label):
                errors.append(
                    f"{exercise.exercise_id}: {bucket_name} conflates prohibition with 'don't have to'."
                )
            if NO_OBLIGATION_CUES.search(label) and MUSTNT_EXPR.search(label):
                errors.append(
                    f"{exercise.exercise_id}: {bucket_name} conflates lack of obligation with 'mustn't'."
                )

        # Check item-to-bucket semantic alignment when labels explicitly contrast mustn't vs don't have to
        a_is_prohibition = bool(
            PROHIBITION_CUES.search(exercise.bucket_a_label)
            or MUSTNT_EXPR.search(exercise.bucket_a_label)
        )
        b_is_no_obligation = bool(
            NO_OBLIGATION_CUES.search(exercise.bucket_b_label)
            or DONT_HAVE_TO_EXPR.search(exercise.bucket_b_label)
        )
        b_is_prohibition = bool(
            PROHIBITION_CUES.search(exercise.bucket_b_label)
            or MUSTNT_EXPR.search(exercise.bucket_b_label)
        )
        a_is_no_obligation = bool(
            NO_OBLIGATION_CUES.search(exercise.bucket_a_label)
            or DONT_HAVE_TO_EXPR.search(exercise.bucket_a_label)
        )
        if (a_is_prohibition and b_is_no_obligation) or (b_is_prohibition and a_is_no_obligation):
            prohibition_bucket = "A" if a_is_prohibition else "B"
            no_obligation_bucket = "B" if a_is_prohibition else "A"
            for item in exercise.items:
                if DONT_HAVE_TO_EXPR.search(item.text) and item.correct_bucket == prohibition_bucket:
                    errors.append(
                        f"{exercise.exercise_id}: item '{item.text}' uses 'don't have to' "
                        "but was assigned to the prohibition bucket."
                    )
                if MUSTNT_EXPR.search(item.text) and item.correct_bucket == no_obligation_bucket:
                    errors.append(
                        f"{exercise.exercise_id}: item '{item.text}' uses 'mustn't' "
                        "but was assigned to the not-necessary bucket."
                    )

    return errors


def validate_pedagogical_guardrails(
    pack: HomeworkPackOutput,
    request: HomeworkGenerationRequest,
) -> list[str]:
    """Node 4 pedagogical guardrail checking child safety, tone, British English, traps, and bands."""
    errors: list[str] = []
    band = request.difficulty_band
    band_defaults = request.profile.band_defaults.get(band, {})
    if not isinstance(band_defaults, dict):
        band_defaults = {}

    # 1. Text-level checks across all student-facing strings
    for label, text in _collect_student_facing_strings(pack):
        for category, pattern in UNSAFE_CHILD_PATTERNS:
            if pattern.search(text):
                errors.append(
                    f"Child safety violation ({category}) detected in {label}."
                )

        for fc_pattern in FREE_CHAT_OR_PII_PATTERNS:
            if fc_pattern.search(text):
                errors.append(
                    f"Zero-free-chat / minor-privacy violation detected in {label}."
                )

        for leak_pattern in BAND_LEAK_PATTERNS:
            if leak_pattern.search(text):
                errors.append(
                    f"Internal learning band label leaked to student in {label}."
                )

        # Skip Americanism check on Spanish-language scaffolding fields (e.g. 'color' is valid Spanish!)
        is_spanish_scaffold = (
            getattr(request.profile, "hint_language", "en") in ("es", "bilingual")
            and (
                label.endswith(".hint")
                or label.endswith(".explanation")
                or label.endswith(".instruction_es")
            )
        )
        if not is_spanish_scaffold:
            for us_term, us_pattern, uk_term in AMERICANISM_PATTERNS:
                if us_pattern.search(text):
                    errors.append(
                        f"British English violation in {label}: replace American '{us_term}' with British '{uk_term}'."
                    )

    # 2. Exercise-level tone, traps, Movers Part 5, and band differentiation
    for ex in pack.exercises:
        for neg_pattern in NEGATIVE_TONE_PATTERNS:
            if neg_pattern.search(ex.positive_feedback):
                errors.append(
                    f"{ex.exercise_id}: positive_feedback contains discouraging tone."
                )
            if neg_pattern.search(ex.hint):
                errors.append(
                    f"{ex.exercise_id}: hint contains discouraging tone."
                )

        # Common trap: mustn't vs don't have to
        errors.extend(_check_mustnt_vs_dont_have_to(ex))

        # Common trap: "in Monday" in accepted answers
        if isinstance(ex, FillBlankBankExercise):
            for ans in ex.accepted_answers:
                if WRONG_DAY_PREPOSITION.search(ans):
                    errors.append(
                        f"{ex.exercise_id}: grammatical error in accepted_answer '{ans}' (use 'on' + day)."
                    )
        elif isinstance(ex, MultipleChoiceExercise):
            correct_opt = ex.options[ex.correct_option_index]
            if WRONG_DAY_PREPOSITION.search(correct_opt):
                errors.append(
                    f"{ex.exercise_id}: grammatical error in correct option '{correct_opt}' (use 'on' + day)."
                )
        elif isinstance(ex, WordUnscrambleExercise):
            for sent in ex.accepted_sentences:
                if WRONG_DAY_PREPOSITION.search(sent):
                    errors.append(
                        f"{ex.exercise_id}: grammatical error in accepted_sentence '{sent}' (use 'on' + day)."
                    )

        # Movers Part 5 guardrail (1-3 words for open cloze gaps)
        if isinstance(ex, ShortTextClozeExercise):
            for gap in ex.gaps:
                if gap.options is None:
                    if gap.max_words > 3:
                        errors.append(
                            f"{ex.exercise_id}: Movers Part 5 gap [{gap.gap_number}] exceeds 3-word limit."
                        )
                    for ans in gap.accepted_answers:
                        if not (1 <= len(ans.split()) <= 3):
                            errors.append(
                                f"{ex.exercise_id}: Movers Part 5 gap [{gap.gap_number}] "
                                f"accepted answer '{ans}' must be 1-3 words."
                            )
                    if band == "support":
                        errors.append(
                            f"{ex.exercise_id}: band differentiation violation — 'support' band "
                            "short_text_cloze must provide multiple-choice options per gap."
                        )

        # Band differentiation rules
        if band == "support":
            max_opts = int(band_defaults.get("max_options", 4))
            if isinstance(ex, MultipleChoiceExercise) and len(ex.options) > max_opts:
                errors.append(
                    f"{ex.exercise_id}: 'support' band multiple_choice exceeds max_options ({max_opts})."
                )
            if isinstance(ex, FillBlankBankExercise) and ex.allow_free_typing:
                errors.append(
                    f"{ex.exercise_id}: 'support' band fill_blank_bank must set allow_free_typing=False."
                )
            if isinstance(ex, WordUnscrambleExercise) and len(ex.scrambled_tokens) > 8:
                errors.append(
                    f"{ex.exercise_id}: 'support' band word_unscramble exceeds 8-token scaffolding limit."
                )
        elif band == "core":
            allow_typing = bool(band_defaults.get("allow_free_typing", False))
            if isinstance(ex, FillBlankBankExercise) and ex.allow_free_typing and not allow_typing:
                errors.append(
                    f"{ex.exercise_id}: 'core' band fill_blank_bank must set allow_free_typing=False."
                )

    return errors
