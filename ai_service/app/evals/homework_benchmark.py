"""Pedagogical calibration benchmark engine for GET 3 homework packs (HW-QA-01).

Generates calibration packs across 3 real GET 3 curriculum weeks in all 3
learning bands (support, core, plus), audits every exercise against
deterministic + pedagogical guardrails, supports optional human teacher review
overrides, computes approval/error/cost KPIs, and exports printable HTML and
Markdown review sheets for Get Idiomas teachers.
"""

import html
import json
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.token_counter import TokenCounter
from app.graphs.homework_generator import (
    PROMPT_VERSION,
    run_homework_generator_pipeline,
)
from app.graphs.homework_generator.guardrails import (
    validate_deterministic_rules,
    validate_pedagogical_guardrails,
)
from app.schemas.homework import (
    BucketSortExercise,
    CurriculumItemPromptContext,
    DialogueResponseExercise,
    DifficultyBand,
    ExerciseUnion,
    FillBlankBankExercise,
    HomeworkGenerationRequest,
    HomeworkPackOutput,
    HomeworkPackType,
    HomeworkProfileContext,
    MultipleChoiceExercise,
    PhonicsSoundMatchExercise,
    ShortTextClozeExercise,
    WordUnscrambleExercise,
)

# Quality KPI thresholds defined in HW-QA-01
TARGET_MIN_APPROVAL_RATE_PCT: Final[float] = 90.0
TARGET_MAX_PEDAGOGICAL_ERROR_RATE_PCT: Final[float] = 5.0
PROJECTED_PRODUCTION_MODEL: Final[str] = "gemini-3.5-flash"

ALL_BANDS: Final[tuple[DifficultyBand, ...]] = ("support", "core", "plus")

DEFAULT_GET3_SEED_PATH: Final[Path] = (
    Path(__file__).resolve().parents[3]
    / "backend"
    / "app"
    / "homework"
    / "seeds"
    / "get3_curriculum.json"
)

TeacherVerdictValue = Literal["approved", "minor_edit", "pedagogical_error"]


@dataclass(frozen=True)
class CalibrationWeekSpec:
    """Definition of one real GET 3 calibration week."""

    week_key: str
    label: str
    description: str
    unit_codes: tuple[str, ...]
    fallback_srs_item_codes: tuple[str, ...]
    teacher_notes: str


CALIBRATION_WEEKS: Final[tuple[CalibrationWeekSpec, ...]] = (
    CalibrationWeekSpec(
        week_key="week_a",
        label="Semana A — Shop Talk (GET3-U2 + GET3-BM1)",
        description=(
            "Food & containers, there is/are + some/any, polite shop requests & offers, "
            "Cambridge A1 Movers Part 2 dialogues, and British numbers 100-1,000."
        ),
        unit_codes=("GET3-U2", "GET3-BM1"),
        fallback_srs_item_codes=("GET3-U5-GRAM-CAN-ABILITY", "GET3-U1-VOCAB-SUBJECTS"),
        teacher_notes=(
            "Focus on polite shopkeeper dialogues, British biscuits/crisps/sweets, "
            "and 'and' in numbers 100-1,000."
        ),
    ),
    CalibrationWeekSpec(
        week_key="week_b",
        label="Semana B — Jobs and Duties (GET3-U4 + GET3-BM2)",
        description=(
            "Jobs vocabulary, have to / has to duties, mustn't vs don't have to, "
            "Why/Because job definitions, and At the Doctor advice."
        ),
        unit_codes=("GET3-U4", "GET3-BM2"),
        fallback_srs_item_codes=("GET3-U1-GRAM-FREQ", "GET3-BM1-REQUESTS-OFFERS"),
        teacher_notes=(
            "Reinforce the distinction between mustn't (not allowed) and "
            "don't have to (not necessary) plus doctor/patient functional dialogues."
        ),
    ),
    CalibrationWeekSpec(
        week_key="week_c",
        label="Semana C — Story Time & Movers Part 5 (GET3-BM4)",
        description=(
            "Past simple regular spelling (-ed/-ied/doubled), irregular past heroes, "
            "story connectors + had to, and Cambridge A1 Movers Part 5 (1-3 word answers)."
        ),
        unit_codes=("GET3-BM4",),
        fallback_srs_item_codes=(
            "GET3-U7-GRAM-PAST-REGULAR",
            "GET3-U8-GRAM-PAST-IRREGULAR",
            "GET3-BM2-HAVE-TO-DUTIES",
        ),
        teacher_notes=(
            "Watch out for Movers Part 5 answers exceeding 3 words and irregular past "
            "forms (went, saw, found, had to)."
        ),
    ),
)

CALIBRATION_WEEKS_BY_KEY: Final[dict[str, CalibrationWeekSpec]] = {
    spec.week_key: spec for spec in CALIBRATION_WEEKS
}


class CalibrationCase(BaseModel):
    """Single (week, difficulty_band) benchmark input case."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    week_key: str
    week_label: str
    week_description: str
    difficulty_band: DifficultyBand
    request: HomeworkGenerationRequest


class TeacherReviewVerdict(BaseModel):
    """Optional human teacher verdict for a specific generated exercise."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    exercise_id: str
    verdict: TeacherVerdictValue
    comment: str = ""


class BenchmarkExerciseAudit(BaseModel):
    """Audit outcome for one individual generated exercise."""

    model_config = ConfigDict(extra="forbid")

    exercise_id: str
    curriculum_item_code: str
    archetype: str
    difficulty_band: DifficultyBand
    approvable_without_edit: bool
    has_pedagogical_error: bool
    verdict_source: Literal["automated", "teacher_review"] = "automated"
    verdict: TeacherVerdictValue = "approved"
    issues: list[str] = Field(default_factory=list)
    teacher_comment: str = ""


class BenchmarkPackResult(BaseModel):
    """Benchmark output and audit metrics for a single (week, band) pack."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    week_key: str
    week_label: str
    week_description: str
    difficulty_band: DifficultyBand
    pack_type: HomeworkPackType
    pack: HomeworkPackOutput
    latency_ms: float = Field(..., ge=0.0)
    projected_production_cost_eur: float = Field(..., ge=0.0)
    deterministic_issues: list[str] = Field(default_factory=list)
    pedagogical_issues: list[str] = Field(default_factory=list)
    exercise_audits: list[BenchmarkExerciseAudit] = Field(default_factory=list)
    approvable_count: int = Field(..., ge=0)
    pedagogical_error_count: int = Field(..., ge=0)
    approval_rate_pct: float = Field(..., ge=0.0, le=100.0)
    pedagogical_error_rate_pct: float = Field(..., ge=0.0, le=100.0)


class BandDifferentiationMetrics(BaseModel):
    """Quantitative band differentiation summary for teacher verification."""

    model_config = ConfigDict(extra="forbid")

    band: DifficultyBand
    pack_count: int = Field(..., ge=0)
    exercise_count: int = Field(..., ge=0)
    distinct_archetypes: list[str] = Field(default_factory=list)
    free_typing_exercises: int = Field(..., ge=0)
    open_cloze_gaps: int = Field(..., ge=0)
    avg_mc_options: float = Field(..., ge=0.0)
    approval_rate_pct: float = Field(..., ge=0.0, le=100.0)


class HomeworkBenchmarkReport(BaseModel):
    """Complete HW-QA-01 pedagogical calibration benchmark report."""

    model_config = ConfigDict(extra="forbid")

    generated_at: str
    profile_code: str
    prompt_version: str
    pack_type: HomeworkPackType
    review_mode: Literal["automated_baseline", "teacher_reviewed"]
    total_packs: int = Field(..., ge=0)
    total_exercises: int = Field(..., ge=0)
    approvable_without_edit_count: int = Field(..., ge=0)
    approval_rate_pct: float = Field(..., ge=0.0, le=100.0)
    pedagogical_error_count: int = Field(..., ge=0)
    pedagogical_error_rate_pct: float = Field(..., ge=0.0, le=100.0)
    target_min_approval_rate_pct: float = TARGET_MIN_APPROVAL_RATE_PCT
    target_max_pedagogical_error_rate_pct: float = TARGET_MAX_PEDAGOGICAL_ERROR_RATE_PCT
    avg_cost_eur: float = Field(..., ge=0.0)
    avg_cost_usd: float = Field(..., ge=0.0)
    projected_production_model: str = PROJECTED_PRODUCTION_MODEL
    projected_avg_cost_eur: float = Field(..., ge=0.0)
    avg_latency_ms: float = Field(..., ge=0.0)
    passed: bool
    band_differentiation: dict[DifficultyBand, BandDifferentiationMetrics]
    pack_results: list[BenchmarkPackResult]


def load_curriculum_seed(seed_path: Path = DEFAULT_GET3_SEED_PATH) -> dict[str, Any]:
    """Load curriculum JSON seed without importing any backend Python modules."""
    if not seed_path.exists():
        raise FileNotFoundError(f"Curriculum seed file not found: {seed_path}")
    parsed = json.loads(seed_path.read_text(encoding="utf-8"))
    if not isinstance(parsed, dict) or "profile" not in parsed or "units" not in parsed:
        raise ValueError(f"Invalid curriculum seed structure in {seed_path}")
    return parsed


def _to_item_context(raw_item: dict[str, Any]) -> CurriculumItemPromptContext:
    return CurriculumItemPromptContext.model_validate(
        {
            "code": raw_item["code"],
            "title": raw_item["title"],
            "item_type": raw_item["item_type"],
            "target_content": raw_item.get("target_content", {}),
            "common_traps": raw_item.get("common_traps", []),
            "scaffolding_rules": raw_item.get("scaffolding_rules", {}),
            "few_shot_examples": raw_item.get("few_shot_examples", []),
            "recycles_item_codes": raw_item.get("recycles_item_codes", []),
        }
    )


def build_calibration_requests(
    seed_data: dict[str, Any],
    *,
    week_keys: tuple[str, ...] = ("week_a", "week_b", "week_c"),
    bands: tuple[DifficultyBand, ...] = ALL_BANDS,
    pack_type: HomeworkPackType = "daily",
    exercise_count: int = 7,
) -> list[CalibrationCase]:
    """Build CalibrationCase payloads for the requested GET 3 weeks and learning bands."""
    raw_profile = seed_data["profile"]
    profile = HomeworkProfileContext.model_validate(
        {
            "code": raw_profile["code"],
            "name": raw_profile["name"],
            "age_min": raw_profile["age_min"],
            "age_max": raw_profile["age_max"],
            "cefr_level": raw_profile["cefr_level"],
            "session_minutes_target": raw_profile.get("session_minutes_target", 10),
            "allowed_archetypes": raw_profile["allowed_archetypes"],
            "band_defaults": raw_profile.get("band_defaults", {}),
            "tone_guidelines": raw_profile.get("tone_guidelines", ""),
        }
    )

    units_by_code: dict[str, dict[str, Any]] = {
        str(unit["code"]): unit for unit in seed_data["units"]
    }
    items_by_code: dict[str, CurriculumItemPromptContext] = {}
    for unit in seed_data["units"]:
        for raw_item in unit.get("items", []):
            ctx = _to_item_context(raw_item)
            items_by_code[ctx.code] = ctx

    cases: list[CalibrationCase] = []
    for week_key in week_keys:
        if week_key not in CALIBRATION_WEEKS_BY_KEY:
            raise ValueError(
                f"Unknown calibration week '{week_key}'. "
                f"Valid weeks: {sorted(CALIBRATION_WEEKS_BY_KEY)}"
            )
        week_spec = CALIBRATION_WEEKS_BY_KEY[week_key]

        weekly_items: list[CurriculumItemPromptContext] = []
        weekly_codes: set[str] = set()
        for unit_code in week_spec.unit_codes:
            if unit_code not in units_by_code:
                raise ValueError(
                    f"Required unit '{unit_code}' for {week_key} missing from seed."
                )
            for raw_item in units_by_code[unit_code].get("items", []):
                ctx = _to_item_context(raw_item)
                if ctx.code not in weekly_codes:
                    weekly_items.append(ctx)
                    weekly_codes.add(ctx.code)

        # Select up to 2 SRS review items recycled by the week's items (or fallback codes)
        srs_items: list[CurriculumItemPromptContext] = []
        seen_srs: set[str] = set()
        candidate_srs_codes: list[str] = []
        for item in weekly_items:
            candidate_srs_codes.extend(item.recycles_item_codes)
        candidate_srs_codes.extend(week_spec.fallback_srs_item_codes)

        for code in candidate_srs_codes:
            if code in weekly_codes or code in seen_srs:
                continue
            if code in items_by_code:
                srs_items.append(items_by_code[code])
                seen_srs.add(code)
            if len(srs_items) >= 2:
                break

        for band in bands:
            req = HomeworkGenerationRequest(
                profile=profile,
                pack_type=pack_type,
                difficulty_band=band,
                weekly_items=weekly_items,
                srs_review_items=srs_items,
                teacher_notes=week_spec.teacher_notes,
                previous_prompts_to_avoid=[],
                exercise_count=exercise_count,
            )
            cases.append(
                CalibrationCase(
                    case_id=f"{week_key}_{band}",
                    week_key=week_key,
                    week_label=week_spec.label,
                    week_description=week_spec.description,
                    difficulty_band=band,
                    request=req,
                )
            )

    return cases


def _audit_pack_exercises(
    pack: HomeworkPackOutput,
    deterministic_issues: list[str],
    pedagogical_issues: list[str],
) -> list[BenchmarkExerciseAudit]:
    audits: list[BenchmarkExerciseAudit] = []
    for ex in pack.exercises:
        ex_det = [err for err in deterministic_issues if ex.exercise_id in err]
        ex_ped = [err for err in pedagogical_issues if ex.exercise_id in err]
        combined_issues = ex_det + ex_ped
        has_ped_err = bool(ex_ped) or any(
            "curriculum_item_code" in err or "archetype" in err or "PII" in err
            for err in ex_det
        )
        verdict: TeacherVerdictValue
        if has_ped_err:
            verdict = "pedagogical_error"
        elif combined_issues:
            verdict = "minor_edit"
        else:
            verdict = "approved"

        audits.append(
            BenchmarkExerciseAudit(
                exercise_id=ex.exercise_id,
                curriculum_item_code=ex.curriculum_item_code,
                archetype=ex.archetype,
                difficulty_band=ex.difficulty_band,
                approvable_without_edit=(verdict == "approved"),
                has_pedagogical_error=has_ped_err,
                verdict_source="automated",
                verdict=verdict,
                issues=combined_issues,
            )
        )
    return audits


def _compute_band_differentiation(
    pack_results: list[BenchmarkPackResult],
) -> dict[DifficultyBand, BandDifferentiationMetrics]:
    summary: dict[DifficultyBand, BandDifferentiationMetrics] = {}
    for band in ALL_BANDS:
        band_packs = [p for p in pack_results if p.difficulty_band == band]
        exercises: list[ExerciseUnion] = [
            ex for p in band_packs for ex in p.pack.exercises
        ]
        audits = [a for p in band_packs for a in p.exercise_audits]
        distinct_archetypes: list[str] = sorted({str(ex.archetype) for ex in exercises})
        free_typing_count = sum(
            1
            for ex in exercises
            if isinstance(ex, FillBlankBankExercise) and ex.allow_free_typing
        )
        open_cloze_gaps = sum(
            1
            for ex in exercises
            if isinstance(ex, ShortTextClozeExercise)
            for gap in ex.gaps
            if gap.options is None
        )
        mc_option_counts = [
            len(ex.options)
            for ex in exercises
            if isinstance(ex, MultipleChoiceExercise)
        ]
        avg_mc = (
            round(sum(mc_option_counts) / len(mc_option_counts), 2)
            if mc_option_counts
            else 0.0
        )
        approved_count = sum(1 for a in audits if a.approvable_without_edit)
        approval_pct = (
            round((approved_count / len(audits)) * 100.0, 2) if audits else 0.0
        )
        summary[band] = BandDifferentiationMetrics(
            band=band,
            pack_count=len(band_packs),
            exercise_count=len(exercises),
            distinct_archetypes=distinct_archetypes,
            free_typing_exercises=free_typing_count,
            open_cloze_gaps=open_cloze_gaps,
            avg_mc_options=avg_mc,
            approval_rate_pct=approval_pct,
        )
    return summary


def _aggregate_report(
    *,
    profile_code: str,
    pack_type: HomeworkPackType,
    pack_results: list[BenchmarkPackResult],
    review_mode: Literal["automated_baseline", "teacher_reviewed"],
) -> HomeworkBenchmarkReport:
    total_packs = len(pack_results)
    total_exercises = sum(len(p.exercise_audits) for p in pack_results)
    approvable_total = sum(p.approvable_count for p in pack_results)
    ped_error_total = sum(p.pedagogical_error_count for p in pack_results)

    approval_rate = (
        round((approvable_total / total_exercises) * 100.0, 2)
        if total_exercises > 0
        else 0.0
    )
    ped_error_rate = (
        round((ped_error_total / total_exercises) * 100.0, 2)
        if total_exercises > 0
        else 0.0
    )

    avg_cost_eur = (
        round(
            sum(p.pack.token_usage.estimated_cost_eur for p in pack_results)
            / total_packs,
            6,
        )
        if total_packs > 0
        else 0.0
    )
    avg_cost_usd = (
        round(
            sum(p.pack.token_usage.estimated_cost_usd for p in pack_results)
            / total_packs,
            6,
        )
        if total_packs > 0
        else 0.0
    )
    projected_avg_eur = (
        round(
            sum(p.projected_production_cost_eur for p in pack_results) / total_packs,
            6,
        )
        if total_packs > 0
        else 0.0
    )
    avg_latency_ms = (
        round(sum(p.latency_ms for p in pack_results) / total_packs, 2)
        if total_packs > 0
        else 0.0
    )

    passed = (
        total_exercises > 0
        and approval_rate >= TARGET_MIN_APPROVAL_RATE_PCT
        and ped_error_rate < TARGET_MAX_PEDAGOGICAL_ERROR_RATE_PCT
    )

    return HomeworkBenchmarkReport(
        generated_at=datetime.now(UTC).isoformat(),
        profile_code=profile_code,
        prompt_version=PROMPT_VERSION,
        pack_type=pack_type,
        review_mode=review_mode,
        total_packs=total_packs,
        total_exercises=total_exercises,
        approvable_without_edit_count=approvable_total,
        approval_rate_pct=approval_rate,
        pedagogical_error_count=ped_error_total,
        pedagogical_error_rate_pct=ped_error_rate,
        avg_cost_eur=avg_cost_eur,
        avg_cost_usd=avg_cost_usd,
        projected_avg_cost_eur=projected_avg_eur,
        avg_latency_ms=avg_latency_ms,
        passed=passed,
        band_differentiation=_compute_band_differentiation(pack_results),
        pack_results=pack_results,
    )


async def run_homework_calibration_batch(
    *,
    seed_path: Path = DEFAULT_GET3_SEED_PATH,
    week_keys: tuple[str, ...] = ("week_a", "week_b", "week_c"),
    bands: tuple[DifficultyBand, ...] = ALL_BANDS,
    pack_type: HomeworkPackType = "daily",
    exercise_count: int = 7,
) -> HomeworkBenchmarkReport:
    """Execute homework_generator_graph across GET 3 calibration weeks and bands."""
    seed_data = load_curriculum_seed(seed_path)
    cases = build_calibration_requests(
        seed_data,
        week_keys=week_keys,
        bands=bands,
        pack_type=pack_type,
        exercise_count=exercise_count,
    )

    pack_results: list[BenchmarkPackResult] = []
    for case in cases:
        t0 = time.perf_counter()
        pack = await run_homework_generator_pipeline(case.request)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        _, det_issues = validate_deterministic_rules(
            pack.model_dump(mode="json"),
            case.request,
            case.request.previous_prompts_to_avoid,
        )
        ped_issues = validate_pedagogical_guardrails(pack, case.request)
        audits = _audit_pack_exercises(pack, det_issues, ped_issues)

        approvable = sum(1 for a in audits if a.approvable_without_edit)
        ped_errors = sum(1 for a in audits if a.has_pedagogical_error)
        total_ex = len(audits)

        projected_eur = (
            pack.token_usage.estimated_cost_eur
            if pack.token_usage.estimated_cost_eur > 0.0
            else TokenCounter.calculate_cost_eur(
                prompt_tokens=pack.token_usage.input_tokens,
                completion_tokens=pack.token_usage.output_tokens,
                model_name=PROJECTED_PRODUCTION_MODEL,
            )
        )

        pack_results.append(
            BenchmarkPackResult(
                case_id=case.case_id,
                week_key=case.week_key,
                week_label=case.week_label,
                week_description=case.week_description,
                difficulty_band=case.difficulty_band,
                pack_type=case.request.pack_type,
                pack=pack,
                latency_ms=latency_ms,
                projected_production_cost_eur=projected_eur,
                deterministic_issues=det_issues,
                pedagogical_issues=ped_issues,
                exercise_audits=audits,
                approvable_count=approvable,
                pedagogical_error_count=ped_errors,
                approval_rate_pct=round((approvable / total_ex) * 100.0, 2)
                if total_ex
                else 0.0,
                pedagogical_error_rate_pct=round((ped_errors / total_ex) * 100.0, 2)
                if total_ex
                else 0.0,
            )
        )

    profile_code = str(seed_data["profile"]["code"])
    return _aggregate_report(
        profile_code=profile_code,
        pack_type=pack_type,
        pack_results=pack_results,
        review_mode="automated_baseline",
    )


def evaluate_teacher_review_feedback(
    report: HomeworkBenchmarkReport,
    verdicts: list[TeacherReviewVerdict],
) -> HomeworkBenchmarkReport:
    """Apply human teacher verdicts to a calibration report and recompute KPIs."""
    verdict_map: dict[tuple[str, str], TeacherReviewVerdict] = {
        (v.case_id, v.exercise_id): v for v in verdicts
    }

    updated_packs: list[BenchmarkPackResult] = []
    for pack_res in report.pack_results:
        new_audits: list[BenchmarkExerciseAudit] = []
        for audit in pack_res.exercise_audits:
            override = verdict_map.get((pack_res.case_id, audit.exercise_id))
            if override is not None:
                new_audits.append(
                    audit.model_copy(
                        update={
                            "verdict_source": "teacher_review",
                            "verdict": override.verdict,
                            "approvable_without_edit": override.verdict == "approved",
                            "has_pedagogical_error": override.verdict
                            == "pedagogical_error",
                            "teacher_comment": override.comment,
                        }
                    )
                )
            else:
                new_audits.append(audit)

        approvable = sum(1 for a in new_audits if a.approvable_without_edit)
        ped_errors = sum(1 for a in new_audits if a.has_pedagogical_error)
        total_ex = len(new_audits)

        updated_packs.append(
            pack_res.model_copy(
                update={
                    "exercise_audits": new_audits,
                    "approvable_count": approvable,
                    "pedagogical_error_count": ped_errors,
                    "approval_rate_pct": round((approvable / total_ex) * 100.0, 2)
                    if total_ex
                    else 0.0,
                    "pedagogical_error_rate_pct": round(
                        (ped_errors / total_ex) * 100.0, 2
                    )
                    if total_ex
                    else 0.0,
                }
            )
        )

    return _aggregate_report(
        profile_code=report.profile_code,
        pack_type=report.pack_type,
        pack_results=updated_packs,
        review_mode="teacher_reviewed",
    )


def _format_exercise_body_md(ex: ExerciseUnion) -> list[str]:
    lines: list[str] = []
    if isinstance(ex, MultipleChoiceExercise):
        for idx, opt in enumerate(ex.options):
            marker = " **(Correcta)**" if idx == ex.correct_option_index else ""
            lines.append(f"  - {chr(65 + idx)}) {opt}{marker}")
    elif isinstance(ex, DialogueResponseExercise):
        lines.append(f"  - **{ex.speaker_name}:** *\"{ex.speaker_line}\"*")
        for idx, opt in enumerate(ex.options):
            marker = " **(Correcta)**" if idx == ex.correct_option_index else ""
            lines.append(f"  - {chr(65 + idx)}) {opt}{marker}")
    elif isinstance(ex, FillBlankBankExercise):
        lines.append(f"  - **Frase:** `{ex.sentence_template}`")
        bank_str = ", ".join(ex.word_bank) if ex.word_bank else "(sin banco — escritura libre)"
        lines.append(f"  - **Banco de palabras:** {bank_str} | `allow_free_typing={ex.allow_free_typing}`")
        lines.append(f"  - **Respuestas aceptadas:** {', '.join(ex.accepted_answers)}")
    elif isinstance(ex, WordUnscrambleExercise):
        lines.append(f"  - **Fichas desordenadas:** {' | '.join(ex.scrambled_tokens)}")
        lines.append(f"  - **Frases aceptadas:** {' / '.join(ex.accepted_sentences)}")
    elif isinstance(ex, BucketSortExercise):
        lines.append(f"  - **Caja A:** {ex.bucket_a_label} | **Caja B:** {ex.bucket_b_label}")
        for item in ex.items:
            lines.append(f"    - `{item.text}` → **Caja {item.correct_bucket}**")
    elif isinstance(ex, ShortTextClozeExercise):
        lines.append(f"  - **Texto con huecos:** {ex.text}")
        for gap in ex.gaps:
            mode = (
                f"Opciones: {', '.join(gap.options)}"
                if gap.options is not None
                else f"Abierto (Movers Part 5, máx. {gap.max_words} palabras)"
            )
            lines.append(
                f"    - Hueco `[{gap.gap_number}]` ({mode}) → **{', '.join(gap.accepted_answers)}**"
            )
    elif isinstance(ex, PhonicsSoundMatchExercise):
        lines.append(
            f"  - **Fonema:** `{ex.target_phoneme}` | **Audio:** `{ex.audio_asset_key}`"
        )
        for idx, opt in enumerate(ex.options):
            marker = " **(Correcta)**" if idx == ex.correct_option_index else ""
            lines.append(f"  - {chr(65 + idx)}) {opt}{marker}")
    return lines


def render_teacher_review_markdown(report: HomeworkBenchmarkReport) -> str:
    """Render a scannable Markdown calibration report for GET 3 teachers."""
    status_badge = "APROBADO" if report.passed else "REQUIERE AJUSTES"
    lines: list[str] = [
        f"# Benchmark Pedagógico GET 3 — Revisión Docente (`{report.prompt_version}`)",
        "",
        "> **USO INTERNO DOCENTE:** Las bandas `Support / Core / Plus` y las respuestas correctas",
        "> mostradas en este informe nunca son visibles para alumnos ni familias.",
        "",
        "## 1. Resumen Ejecutivo de Calidad",
        "",
        "| Métrica | Resultado | Objetivo `HW-QA-01` | Estado |",
        "| :--- | ---: | ---: | :--- |",
        f"| Veredicto global (`{report.review_mode}`) | **{status_badge}** | Aprobado | {'PASS' if report.passed else 'FAIL'} |",
        f"| Packs generados / Ejercicios totales | {report.total_packs} / {report.total_exercises} | 9 packs (3 semanas × 3 bandas) | OK |",
        f"| Tasa aprobable sin edición | **{report.approval_rate_pct:.1f}%** ({report.approvable_without_edit_count}/{report.total_exercises}) | ≥ {report.target_min_approval_rate_pct:.0f}% | {'PASS' if report.approval_rate_pct >= report.target_min_approval_rate_pct else 'FAIL'} |",
        f"| Tasa de errores pedagógicos | **{report.pedagogical_error_rate_pct:.1f}%** ({report.pedagogical_error_count}/{report.total_exercises}) | < {report.target_max_pedagogical_error_rate_pct:.0f}% | {'PASS' if report.pedagogical_error_rate_pct < report.target_max_pedagogical_error_rate_pct else 'FAIL'} |",
        f"| Coste medio real por pack (EUR / USD) | €{report.avg_cost_eur:.6f} / ${report.avg_cost_usd:.6f} | Trazable (`BE-14`) | OK |",
        f"| Coste proyectado `{report.projected_production_model}` | €{report.projected_avg_cost_eur:.6f} / pack | Bajo coste | OK |",
        f"| Latencia media por pack | {report.avg_latency_ms:.2f} ms | < 12 000 ms | {'PASS' if report.avg_latency_ms < 12000 else 'FAIL'} |",
        "",
        "## 2. Diferenciación por Banda (`Support` / `Core` / `Plus`)",
        "",
        "| Banda | Packs | Ejercicios | Arquetipos | Escritura libre | Huecos Movers Part 5 | Media opciones MC | Aprobación |",
        "| :--- | ---: | ---: | :--- | ---: | ---: | ---: | ---: |",
    ]

    for band in ALL_BANDS:
        m = report.band_differentiation[band]
        lines.append(
            f"| `{band.upper()}` | {m.pack_count} | {m.exercise_count} | "
            f"{', '.join(m.distinct_archetypes) or '-'} | {m.free_typing_exercises} | "
            f"{m.open_cloze_gaps} | {m.avg_mc_options:.2f} | {m.approval_rate_pct:.1f}% |"
        )

    lines.extend(["", "## 3. Lote de Calibración por Semana y Banda", ""])

    grouped_weeks: list[str] = []
    for pr in report.pack_results:
        if pr.week_key not in grouped_weeks:
            grouped_weeks.append(pr.week_key)

    for wk in grouped_weeks:
        week_packs = [p for p in report.pack_results if p.week_key == wk]
        lines.append(f"### {week_packs[0].week_label}")
        lines.append(f"*{week_packs[0].week_description}*")
        lines.append("")

        for pr in week_packs:
            lines.append(
                f"#### Banda `{pr.difficulty_band.upper()}` — `{pr.pack.pack_title}` "
                f"({len(pr.pack.exercises)} ejercicios · ~{pr.pack.estimated_minutes} min · "
                f"Aprobación: {pr.approval_rate_pct:.1f}%)"
            )
            lines.append("")
            audits_by_id = {a.exercise_id: a for a in pr.exercise_audits}
            for ex in pr.pack.exercises:
                audit = audits_by_id[ex.exercise_id]
                lines.append(
                    f"- **{ex.exercise_id}** | `{ex.archetype}` | `{ex.curriculum_item_code}` | "
                    f"Estado: `{audit.verdict}`"
                )
                lines.append(f"  - **Enunciado:** {ex.prompt}")
                lines.extend(_format_exercise_body_md(ex))
                lines.append(f"  - **Pista:** {ex.hint}")
                lines.append(f"  - **Refuerzo positivo:** {ex.positive_feedback}")
                lines.append(
                    "  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`"
                )
            lines.append("")

    return "\n".join(lines) + "\n"


def _render_exercise_body_html(ex: ExerciseUnion) -> str:
    esc = html.escape
    if isinstance(ex, MultipleChoiceExercise):
        items = []
        for idx, opt in enumerate(ex.options):
            cls = "option correct" if idx == ex.correct_option_index else "option"
            tag = " ✓" if idx == ex.correct_option_index else ""
            items.append(f'<li class="{cls}">{chr(65 + idx)}) {esc(opt)}{tag}</li>')
        return f'<ul class="options">{"".join(items)}</ul>'

    if isinstance(ex, DialogueResponseExercise):
        items = []
        for idx, opt in enumerate(ex.options):
            cls = "option correct" if idx == ex.correct_option_index else "option"
            tag = " ✓" if idx == ex.correct_option_index else ""
            items.append(f'<li class="{cls}">{chr(65 + idx)}) {esc(opt)}{tag}</li>')
        return (
            f'<div class="dialogue"><strong>{esc(ex.speaker_name)}:</strong> '
            f'&ldquo;{esc(ex.speaker_line)}&rdquo;</div>'
            f'<ul class="options">{"".join(items)}</ul>'
        )

    if isinstance(ex, FillBlankBankExercise):
        bank = (
            " ".join(f'<span class="chip">{esc(w)}</span>' for w in ex.word_bank)
            if ex.word_bank
            else '<span class="muted">Escritura libre controlada</span>'
        )
        typing_tag = "Sí (Plus)" if ex.allow_free_typing else "No (Banco táctil)"
        return (
            f'<p class="sentence"><strong>Frase:</strong> {esc(ex.sentence_template)}</p>'
            f'<p><strong>Banco:</strong> {bank} · <em>Escritura libre:</em> {typing_tag}</p>'
            f'<p><strong>Aceptadas:</strong> <span class="correct">{esc(", ".join(ex.accepted_answers))}</span></p>'
        )

    if isinstance(ex, WordUnscrambleExercise):
        chips = " ".join(
            f'<span class="chip">{esc(tok)}</span>' for tok in ex.scrambled_tokens
        )
        return (
            f'<p><strong>Fichas:</strong> {chips}</p>'
            f'<p><strong>Solución:</strong> <span class="correct">{esc(" / ".join(ex.accepted_sentences))}</span></p>'
        )

    if isinstance(ex, BucketSortExercise):
        rows = "".join(
            f'<li>{esc(it.text)} &rarr; <strong class="correct">Caja {esc(it.correct_bucket)}</strong></li>'
            for it in ex.items
        )
        return (
            f'<p><strong>Caja A:</strong> {esc(ex.bucket_a_label)} &nbsp;|&nbsp; '
            f'<strong>Caja B:</strong> {esc(ex.bucket_b_label)}</p>'
            f'<ul class="options">{rows}</ul>'
        )

    if isinstance(ex, ShortTextClozeExercise):
        gap_rows = []
        for gap in ex.gaps:
            mode = (
                f"Opciones: {esc(', '.join(gap.options))}"
                if gap.options is not None
                else f"Movers Part 5 abierto (máx. {gap.max_words} palabras)"
            )
            gap_rows.append(
                f"<li>Hueco [{gap.gap_number}] ({mode}) &rarr; "
                f'<strong class="correct">{esc(", ".join(gap.accepted_answers))}</strong></li>'
            )
        return (
            f'<p class="cloze-text">{esc(ex.text)}</p>'
            f'<ul class="options">{"".join(gap_rows)}</ul>'
        )

    # PhonicsSoundMatchExercise
    items = []
    for idx, opt in enumerate(ex.options):
        cls = "option correct" if idx == ex.correct_option_index else "option"
        tag = " ✓" if idx == ex.correct_option_index else ""
        items.append(f'<li class="{cls}">{chr(65 + idx)}) {esc(opt)}{tag}</li>')
    return (
        f'<p><strong>Fonema:</strong> {esc(ex.target_phoneme)} · '
        f'<strong>Audio:</strong> <code>{esc(ex.audio_asset_key)}</code></p>'
        f'<ul class="options">{"".join(items)}</ul>'
    )


def render_teacher_review_html(report: HomeworkBenchmarkReport) -> str:
    """Render a self-contained, printable HTML5 calibration report for GET 3 teachers."""
    esc = html.escape
    status_cls = "pass" if report.passed else "fail"
    status_txt = "APROBADO" if report.passed else "REQUIERE AJUSTES"

    band_rows = []
    for band in ALL_BANDS:
        m = report.band_differentiation[band]
        band_rows.append(
            f"<tr>"
            f'<td><span class="badge band-{band}">{band.upper()}</span></td>'
            f"<td>{m.pack_count}</td>"
            f"<td>{m.exercise_count}</td>"
            f"<td>{esc(', '.join(m.distinct_archetypes) or '-')}</td>"
            f"<td>{m.free_typing_exercises}</td>"
            f"<td>{m.open_cloze_gaps}</td>"
            f"<td>{m.avg_mc_options:.2f}</td>"
            f"<td><strong>{m.approval_rate_pct:.1f}%</strong></td>"
            f"</tr>"
        )

    week_sections: list[str] = []
    grouped_weeks: list[str] = []
    for pr in report.pack_results:
        if pr.week_key not in grouped_weeks:
            grouped_weeks.append(pr.week_key)

    for wk in grouped_weeks:
        week_packs = [p for p in report.pack_results if p.week_key == wk]
        pack_blocks: list[str] = []
        for pr in week_packs:
            audits_by_id = {a.exercise_id: a for a in pr.exercise_audits}
            ex_cards: list[str] = []
            for ex in pr.pack.exercises:
                audit = audits_by_id[ex.exercise_id]
                body_html = _render_exercise_body_html(ex)
                ex_cards.append(
                    f'<article class="exercise-card">'
                    f'<div class="ex-header">'
                    f"<strong>{esc(ex.exercise_id)}</strong>"
                    f'<span class="pill">{esc(ex.archetype)}</span>'
                    f'<span class="code">{esc(ex.curriculum_item_code)}</span>'
                    f'<span class="verdict verdict-{esc(audit.verdict)}">{esc(audit.verdict)}</span>'
                    f"</div>"
                    f'<p class="prompt">{esc(ex.prompt)}</p>'
                    f"{body_html}"
                    f'<div class="meta-box">'
                    f"<span><strong>Pista:</strong> {esc(ex.hint)}</span><br/>"
                    f"<span><strong>Refuerzo:</strong> {esc(ex.positive_feedback)}</span>"
                    f"</div>"
                    f'<div class="review-boxes">'
                    f'<label><input type="checkbox" /> Aprobado sin edición</label>'
                    f'<label><input type="checkbox" /> Edición menor</label>'
                    f'<label><input type="checkbox" /> Error pedagógico</label>'
                    f"</div>"
                    f"</article>"
                )
            pack_blocks.append(
                f'<section class="pack-block">'
                f'<h3><span class="badge band-{pr.difficulty_band}">{pr.difficulty_band.upper()}</span> '
                f"{esc(pr.pack.pack_title)} "
                f'<span class="muted">({len(pr.pack.exercises)} ejercicios · ~{pr.pack.estimated_minutes} min · '
                f"€{pr.projected_production_cost_eur:.5f} est.)</span></h3>"
                f'{"".join(ex_cards)}'
                f"</section>"
            )

        week_sections.append(
            f'<section class="week-section">'
            f"<h2>{esc(week_packs[0].week_label)}</h2>"
            f'<p class="muted">{esc(week_packs[0].week_description)}</p>'
            f'{"".join(pack_blocks)}'
            f"</section>"
        )

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Benchmark Pedagógico GET 3 — Revisión Docente ({esc(report.prompt_version)})</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 0; padding: 24px; background: #f8fafc; color: #0f172a; line-height: 1.5; }}
    .container {{ max-width: 1080px; margin: 0 auto; }}
    .notice {{ background: #fef3c7; border-left: 4px solid #d97706; padding: 12px 16px; border-radius: 6px; margin-bottom: 20px; font-size: 0.95rem; }}
    .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; margin: 16px 0 24px; }}
    .kpi {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px; }}
    .kpi .label {{ font-size: 0.8rem; color: #475569; text-transform: uppercase; letter-spacing: 0.04em; }}
    .kpi .value {{ font-size: 1.4rem; font-weight: 700; margin-top: 4px; }}
    .pass {{ color: #15803d; }}
    .fail {{ color: #b91c1c; }}
    table {{ width: 100%; border-collapse: collapse; background: #fff; border-radius: 8px; overflow: hidden; margin-bottom: 24px; font-size: 0.9rem; }}
    th, td {{ border: 1px solid #e2e8f0; padding: 8px 10px; text-align: left; }}
    th {{ background: #f1f5f9; }}
    .badge {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 0.75rem; font-weight: 700; }}
    .band-support {{ background: #dbeafe; color: #1d4ed8; }}
    .band-core {{ background: #dcfce7; color: #15803d; }}
    .band-plus {{ background: #f3e8ff; color: #7e22ce; }}
    .week-section {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 20px; margin-bottom: 24px; }}
    .pack-block {{ margin-top: 18px; border-top: 1px solid #e2e8f0; padding-top: 14px; }}
    .exercise-card {{ border: 1px solid #cbd5e1; border-radius: 8px; padding: 14px; margin: 12px 0; background: #fcfcfd; break-inside: avoid; }}
    .ex-header {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 8px; }}
    .pill {{ background: #e2e8f0; padding: 2px 8px; border-radius: 6px; font-size: 0.8rem; font-family: monospace; }}
    .code {{ color: #334155; font-size: 0.8rem; font-family: monospace; }}
    .verdict {{ margin-left: auto; font-size: 0.75rem; font-weight: 700; padding: 2px 8px; border-radius: 6px; }}
    .verdict-approved {{ background: #dcfce7; color: #166534; }}
    .verdict-minor_edit {{ background: #fef9c3; color: #854d0e; }}
    .verdict-pedagogical_error {{ background: #fee2e2; color: #991b1b; }}
    .prompt {{ font-weight: 600; white-space: pre-line; margin: 6px 0 10px; }}
    .options {{ margin: 6px 0 10px 20px; }}
    .correct {{ color: #15803d; font-weight: 700; }}
    .chip {{ display: inline-block; background: #e0f2fe; color: #0369a1; padding: 2px 8px; border-radius: 6px; margin: 2px; font-size: 0.85rem; }}
    .dialogue {{ background: #f1f5f9; padding: 8px 12px; border-radius: 6px; margin: 6px 0; }}
    .meta-box {{ background: #f8fafc; border-left: 3px solid #94a3b8; padding: 8px 10px; font-size: 0.88rem; margin-top: 8px; }}
    .review-boxes {{ display: flex; gap: 18px; flex-wrap: wrap; margin-top: 10px; padding-top: 8px; border-top: 1px dashed #cbd5e1; font-size: 0.88rem; }}
    .muted {{ color: #64748b; font-size: 0.9rem; }}
    @media print {{ body {{ background: #fff; padding: 0; }} .week-section {{ border: none; }} }}
  </style>
</head>
<body>
  <div class="container">
    <h1>Benchmark Pedagógico GET 3 — Calibración Docente</h1>
    <p class="muted">Perfil: <strong>{esc(report.profile_code)}</strong> · Prompt: <code>{esc(report.prompt_version)}</code> · Modo: <code>{esc(report.review_mode)}</code> · Generado: {esc(report.generated_at)}</p>

    <div class="notice">
      <strong>USO INTERNO DOCENTE:</strong> Las bandas <code>Support / Core / Plus</code> y las soluciones resaltadas en verde son exclusivamente para validación del equipo docente y nunca son visibles para alumnos ni familias.
    </div>

    <div class="kpis">
      <div class="kpi"><div class="label">Veredicto HW-QA-01</div><div class="value {status_cls}">{status_txt}</div></div>
      <div class="kpi"><div class="label">Aprobables sin edición</div><div class="value">{report.approval_rate_pct:.1f}%</div><div class="muted">Objetivo &ge; {report.target_min_approval_rate_pct:.0f}% ({report.approvable_without_edit_count}/{report.total_exercises})</div></div>
      <div class="kpi"><div class="label">Errores pedagógicos</div><div class="value">{report.pedagogical_error_rate_pct:.1f}%</div><div class="muted">Objetivo &lt; {report.target_max_pedagogical_error_rate_pct:.0f}% ({report.pedagogical_error_count}/{report.total_exercises})</div></div>
      <div class="kpi"><div class="label">Coste est. / pack</div><div class="value">&euro;{report.projected_avg_cost_eur:.5f}</div><div class="muted">Ref: {esc(report.projected_production_model)}</div></div>
      <div class="kpi"><div class="label">Latencia media</div><div class="value">{report.avg_latency_ms:.1f} ms</div><div class="muted">Objetivo &lt; 12 000 ms</div></div>
    </div>

    <h2>Diferenciación por Banda</h2>
    <table>
      <thead>
        <tr>
          <th>Banda</th><th>Packs</th><th>Ejercicios</th><th>Arquetipos</th><th>Escritura libre</th><th>Huecos Part 5</th><th>Media opciones MC</th><th>Aprobación</th>
        </tr>
      </thead>
      <tbody>
        {"".join(band_rows)}
      </tbody>
    </table>

    {"".join(week_sections)}
  </div>
</body>
</html>
"""


def export_calibration_reports(
    report: HomeworkBenchmarkReport,
    output_dir: Path,
    prefix: str = "get3_calibration_report",
) -> dict[str, Path]:
    """Write HTML, Markdown, and JSON calibration reports to ``output_dir``."""
    output_dir.mkdir(parents=True, exist_ok=True)
    html_path = output_dir / f"{prefix}.html"
    md_path = output_dir / f"{prefix}.md"
    json_path = output_dir / f"{prefix}.json"

    html_path.write_text(render_teacher_review_html(report), encoding="utf-8")
    md_path.write_text(render_teacher_review_markdown(report), encoding="utf-8")
    json_path.write_text(
        json.dumps(report.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return {"html": html_path, "markdown": md_path, "json": json_path}
