#!/usr/bin/env python3
"""CLI runner for HW-QA-01 GET 3 pedagogical homework calibration benchmark.

Usage (from ai_service/):
    python evals/run_homework_benchmark.py
    python evals/run_homework_benchmark.py --output-dir evals/reports --strict-exit
    python evals/run_homework_benchmark.py --teacher-review path/to/review.json
"""

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import cast

# Ensure ai_service root is importable when invoked as `python evals/run_homework_benchmark.py`
AI_SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(AI_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_ROOT))

from app.core.config import settings  # noqa: E402
from app.evals.homework_benchmark import (  # noqa: E402
    ALL_BANDS,
    CALIBRATION_WEEKS_BY_KEY,
    DEFAULT_GET3_SEED_PATH,
    TeacherReviewVerdict,
    evaluate_teacher_review_feedback,
    export_calibration_reports,
    run_homework_calibration_batch,
)
from app.schemas.homework import DifficultyBand, HomeworkPackType  # noqa: E402


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Generate GET 3 calibration homework packs across 3 real weeks "
            "(Semana A, B, C) and 3 bands (support, core, plus) for teacher QA."
        )
    )
    parser.add_argument(
        "--seed-file",
        type=Path,
        default=DEFAULT_GET3_SEED_PATH,
        help="Path to curriculum JSON seed file (default: GET 3 seed).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=AI_SERVICE_ROOT / "evals" / "reports",
        help="Directory where HTML, Markdown, and JSON reports are exported.",
    )
    parser.add_argument(
        "--weeks",
        type=str,
        default="week_a,week_b,week_c",
        help="Comma-separated calibration weeks (week_a,week_b,week_c).",
    )
    parser.add_argument(
        "--bands",
        type=str,
        default="support,core,plus",
        help="Comma-separated learning bands (support,core,plus).",
    )
    parser.add_argument(
        "--pack-type",
        type=str,
        choices=["daily", "friday_quiz"],
        default="daily",
        help="Pack type to benchmark (daily or friday_quiz).",
    )
    parser.add_argument(
        "--exercise-count",
        type=int,
        default=7,
        help="Number of exercises per generated pack (default: 7).",
    )
    parser.add_argument(
        "--teacher-review",
        type=Path,
        default=None,
        help="Optional JSON file containing human teacher verdicts for the generated batch.",
    )
    parser.add_argument(
        "--provider",
        type=str,
        choices=["mock", "gemini", "openai", "anthropic"],
        default=None,
        help="Override LLM_PROVIDER for this benchmark run (e.g. 'mock' for offline calibration).",
    )
    parser.add_argument(
        "--strict-exit",
        action="store_true",
        help="Exit with code 1 if approval_rate_pct < 90%% or pedagogical_error_rate_pct >= 5%%.",
    )
    return parser.parse_args(argv)


def _load_teacher_verdicts(path: Path) -> list[TeacherReviewVerdict]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    entries = raw.get("verdicts", raw) if isinstance(raw, dict) else raw
    if not isinstance(entries, list):
        raise ValueError("Teacher review file must contain a list of verdict objects.")
    return [TeacherReviewVerdict.model_validate(item) for item in entries]


def main(argv: Sequence[str] | None = None) -> int:
    """Execute calibration batch, export reports, and print concise KPI summary."""
    args = _parse_args(argv)

    week_keys = tuple(w.strip() for w in args.weeks.split(",") if w.strip())
    for wk in week_keys:
        if wk not in CALIBRATION_WEEKS_BY_KEY:
            raise ValueError(
                f"Invalid week '{wk}'. Expected one of: {sorted(CALIBRATION_WEEKS_BY_KEY)}"
            )

    raw_bands = tuple(b.strip() for b in args.bands.split(",") if b.strip())
    for band in raw_bands:
        if band not in ALL_BANDS:
            raise ValueError(f"Invalid band '{band}'. Expected one of: {list(ALL_BANDS)}")
    bands = cast(tuple[DifficultyBand, ...], raw_bands)
    pack_type = cast(HomeworkPackType, args.pack_type)

    original_provider = settings.LLM_PROVIDER
    if args.provider is not None:
        settings.LLM_PROVIDER = args.provider

    try:
        report = asyncio.run(
            run_homework_calibration_batch(
                seed_path=args.seed_file,
                week_keys=week_keys,
                bands=bands,
                pack_type=pack_type,
                exercise_count=args.exercise_count,
            )
        )
    finally:
        settings.LLM_PROVIDER = original_provider

    if args.teacher_review is not None:
        verdicts = _load_teacher_verdicts(args.teacher_review)
        report = evaluate_teacher_review_feedback(report, verdicts)

    paths = export_calibration_reports(report, args.output_dir)

    print("=" * 72)
    print(f"HW-QA-01 GET 3 Homework Calibration Benchmark ({report.prompt_version})")
    print("=" * 72)
    print(f"Packs / Exercises        : {report.total_packs} / {report.total_exercises}")
    print(
        f"Approvable without edit  : {report.approval_rate_pct:.1f}% "
        f"(target >= {report.target_min_approval_rate_pct:.0f}%)"
    )
    print(
        f"Pedagogical error rate   : {report.pedagogical_error_rate_pct:.1f}% "
        f"(target < {report.target_max_pedagogical_error_rate_pct:.0f}%)"
    )
    print(
        f"Avg cost (real / proj.)  : EUR {report.avg_cost_eur:.6f} / "
        f"EUR {report.projected_avg_cost_eur:.6f} ({report.projected_production_model})"
    )
    print(f"Avg latency              : {report.avg_latency_ms:.2f} ms")
    print(f"Verdict                  : {'PASS' if report.passed else 'FAIL'}")
    print(f"HTML report              : {paths['html']}")
    print(f"Markdown report          : {paths['markdown']}")
    print(f"JSON report              : {paths['json']}")
    print("=" * 72)

    if args.strict_exit and not report.passed:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
