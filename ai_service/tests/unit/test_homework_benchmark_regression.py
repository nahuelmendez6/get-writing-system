"""Frozen pedagogical regression & calibration tests for HW-QA-01.

Guards GET 3 calibration quality (>= 90% approvable without edit, < 5%
pedagogical error rate), band differentiation (support / core / plus),
Cambridge A1 Movers Part 5 fidelity, teacher review export (HTML/Markdown/JSON),
and CLI execution across future prompt versions.
"""

import json
import sys
from pathlib import Path

import pytest

from app.evals.homework_benchmark import (
    ALL_BANDS,
    DEFAULT_GET3_SEED_PATH,
    TARGET_MAX_PEDAGOGICAL_ERROR_RATE_PCT,
    TARGET_MIN_APPROVAL_RATE_PCT,
    HomeworkBenchmarkReport,
    TeacherReviewVerdict,
    evaluate_teacher_review_feedback,
    export_calibration_reports,
    render_teacher_review_html,
    render_teacher_review_markdown,
    run_homework_calibration_batch,
)
from app.schemas.homework import ShortTextClozeExercise

AI_SERVICE_ROOT = Path(__file__).resolve().parents[2]
if str(AI_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_ROOT))

from evals import run_homework_benchmark as benchmark_cli  # noqa: E402


@pytest.mark.asyncio
async def test_get3_three_week_calibration_batch_meets_hw_qa_01_targets() -> None:
    """Frozen baseline: 3 real GET 3 weeks x 3 bands pass >=90% approval and <5% error gates."""
    assert DEFAULT_GET3_SEED_PATH.exists(), "GET 3 curriculum seed must exist"

    report = await run_homework_calibration_batch(
        seed_path=DEFAULT_GET3_SEED_PATH,
        week_keys=("week_a", "week_b", "week_c"),
        bands=ALL_BANDS,
        pack_type="daily",
        exercise_count=7,
    )

    assert report.profile_code == "GET_3"
    assert report.total_packs == 9
    assert report.total_exercises == 63
    assert report.approval_rate_pct >= TARGET_MIN_APPROVAL_RATE_PCT
    assert report.pedagogical_error_rate_pct < TARGET_MAX_PEDAGOGICAL_ERROR_RATE_PCT
    assert report.passed is True
    assert report.avg_latency_ms < 12_000.0
    assert report.projected_avg_cost_eur > 0.0
    assert report.projected_avg_cost_eur < 0.05  # Low-cost pilot target per pack

    # Verify all 3 weeks and all 3 bands are present with 0 guardrail defects
    case_ids = {p.case_id for p in report.pack_results}
    expected_ids = {
        f"{wk}_{band}"
        for wk in ("week_a", "week_b", "week_c")
        for band in ALL_BANDS
    }
    assert case_ids == expected_ids
    for pack_res in report.pack_results:
        assert pack_res.deterministic_issues == []
        assert pack_res.pedagogical_issues == []


@pytest.mark.asyncio
async def test_band_differentiation_and_movers_part5_fidelity_across_weeks() -> None:
    """Support, Core, and Plus show measurable differentiation and intact Movers Part 5 stories."""
    report = await run_homework_calibration_batch(
        seed_path=DEFAULT_GET3_SEED_PATH,
        week_keys=("week_a", "week_b", "week_c"),
        bands=ALL_BANDS,
        pack_type="daily",
        exercise_count=7,
    )

    support_metrics = report.band_differentiation["support"]
    core_metrics = report.band_differentiation["core"]
    plus_metrics = report.band_differentiation["plus"]

    # Support strictly prohibits free typing and open cloze gaps
    assert support_metrics.free_typing_exercises == 0
    assert support_metrics.open_cloze_gaps == 0
    assert support_metrics.avg_mc_options <= 3.0

    # Core keeps bank-assisted scaffolding (allow_free_typing=False)
    assert core_metrics.free_typing_exercises == 0

    # Plus stretches learners with open Movers Part 5 gaps and/or controlled free typing
    assert plus_metrics.open_cloze_gaps >= 1
    assert plus_metrics.free_typing_exercises >= 1

    # Week C Plus includes intact Cambridge A1 Movers Part 5 story (untruncated)
    week_c_plus = next(p for p in report.pack_results if p.case_id == "week_c_plus")
    cloze_exercises = [
        ex for ex in week_c_plus.pack.exercises if isinstance(ex, ShortTextClozeExercise)
    ]
    assert len(cloze_exercises) >= 1
    movers_part5 = next(
        (ex for ex in cloze_exercises if any(g.options is None for g in ex.gaps)),
        None,
    )
    assert movers_part5 is not None
    assert "Marcus" in movers_part5.prompt
    assert not movers_part5.prompt.endswith("...")
    assert all(
        1 <= len(ans.split()) <= 3
        for gap in movers_part5.gaps
        if gap.options is None
        for ans in gap.accepted_answers
    )

    # Support and Plus packs are genuinely differentiated in every week
    for wk in ("week_a", "week_b", "week_c"):
        sup = next(p for p in report.pack_results if p.case_id == f"{wk}_support")
        pls = next(p for p in report.pack_results if p.case_id == f"{wk}_plus")
        sup_sig = [(e.archetype, e.prompt) for e in sup.pack.exercises]
        pls_sig = [(e.archetype, e.prompt) for e in pls.pack.exercises]
        assert sup_sig != pls_sig


@pytest.mark.asyncio
async def test_teacher_review_feedback_scoring_and_thresholds() -> None:
    """Human teacher verdicts accurately recompute approval & pedagogical error KPIs."""
    baseline = await run_homework_calibration_batch(
        seed_path=DEFAULT_GET3_SEED_PATH,
        week_keys=("week_a", "week_b", "week_c"),
        bands=ALL_BANDS,
        pack_type="daily",
        exercise_count=7,
    )

    # Case 1: Passing teacher review (60/63 approved = 95.24%, 1/63 error = 1.59%)
    passing_verdicts = [
        TeacherReviewVerdict(
            case_id="week_a_core",
            exercise_id="ex-1",
            verdict="minor_edit",
            comment="Simplify wording slightly.",
        ),
        TeacherReviewVerdict(
            case_id="week_b_plus",
            exercise_id="ex-2",
            verdict="minor_edit",
            comment="Prefer another distractor.",
        ),
        TeacherReviewVerdict(
            case_id="week_c_support",
            exercise_id="ex-3",
            verdict="pedagogical_error",
            comment="Too tricky for support.",
        ),
    ]
    reviewed_pass = evaluate_teacher_review_feedback(baseline, passing_verdicts)
    assert reviewed_pass.review_mode == "teacher_reviewed"
    assert reviewed_pass.approvable_without_edit_count == 60
    assert reviewed_pass.pedagogical_error_count == 1
    assert reviewed_pass.approval_rate_pct == pytest.approx(95.24, abs=0.05)
    assert reviewed_pass.pedagogical_error_rate_pct == pytest.approx(1.59, abs=0.05)
    assert reviewed_pass.passed is True

    # Case 2: Failing teacher review due to pedagogical errors >= 5% (4/63 = 6.35%)
    failing_verdicts = [
        TeacherReviewVerdict(
            case_id="week_a_support",
            exercise_id=f"ex-{idx}",
            verdict="pedagogical_error",
            comment="Out of syllabus.",
        )
        for idx in range(1, 5)
    ]
    reviewed_fail = evaluate_teacher_review_feedback(baseline, failing_verdicts)
    assert reviewed_fail.pedagogical_error_rate_pct >= TARGET_MAX_PEDAGOGICAL_ERROR_RATE_PCT
    assert reviewed_fail.passed is False


@pytest.mark.asyncio
async def test_html_markdown_and_json_exporters_are_valid_and_xss_safe(
    tmp_path: Path,
) -> None:
    """Exporters produce readable teacher HTML/Markdown/JSON with safe HTML escaping."""
    report = await run_homework_calibration_batch(
        seed_path=DEFAULT_GET3_SEED_PATH,
        week_keys=("week_a",),
        bands=("support", "plus"),
        pack_type="daily",
        exercise_count=4,
    )

    # Inject a script-like string into a teacher comment to verify HTML escaping
    reviewed = evaluate_teacher_review_feedback(
        report,
        [
            TeacherReviewVerdict(
                case_id="week_a_support",
                exercise_id="ex-1",
                verdict="approved",
                comment="<script>alert('xss')</script>",
            )
        ],
    )
    # Also ensure HTML escapes prompt content cleanly
    html_out = render_teacher_review_html(reviewed)
    md_out = render_teacher_review_markdown(reviewed)

    assert "<!DOCTYPE html>" in html_out
    assert "INTERNAL TEACHER USE ONLY" in html_out
    assert "Week A" in html_out
    assert "<script>" not in html_out

    assert "# GET 3 Pedagogical Benchmark" in md_out
    assert "[ ] Approved without edits" in md_out
    assert "Band Differentiation" in md_out

    paths = export_calibration_reports(reviewed, tmp_path)
    assert paths["html"].exists()
    assert paths["markdown"].exists()
    assert paths["json"].exists()

    roundtrip = HomeworkBenchmarkReport.model_validate(
        json.loads(paths["json"].read_text(encoding="utf-8"))
    )
    assert roundtrip.total_packs == 2
    assert roundtrip.total_exercises == 8


def test_cli_runner_executes_end_to_end_and_honors_strict_exit(tmp_path: Path) -> None:
    """CLI generates all 3 report formats and exits non-zero when --strict-exit fails."""
    exit_ok = benchmark_cli.main(
        [
            "--output-dir",
            str(tmp_path),
            "--weeks",
            "week_b",
            "--bands",
            "support,core,plus",
            "--pack-type",
            "friday_quiz",
            "--exercise-count",
            "8",
            "--strict-exit",
        ]
    )
    assert exit_ok == 0
    assert (tmp_path / "get3_calibration_report.html").exists()
    assert (tmp_path / "get3_calibration_report.md").exists()
    assert (tmp_path / "get3_calibration_report.json").exists()

    # Failing teacher review JSON triggers exit code 1 under --strict-exit
    failing_review_path = tmp_path / "failing_review.json"
    failing_review_path.write_text(
        json.dumps(
            {
                "verdicts": [
                    {
                        "case_id": "week_b_core",
                        "exercise_id": f"ex-{i}",
                        "verdict": "pedagogical_error",
                        "comment": "Simulated teacher rejection.",
                    }
                    for i in range(1, 5)
                ]
            }
        ),
        encoding="utf-8",
    )

    exit_fail = benchmark_cli.main(
        [
            "--output-dir",
            str(tmp_path / "fail_out"),
            "--weeks",
            "week_b",
            "--bands",
            "core",
            "--exercise-count",
            "7",
            "--teacher-review",
            str(failing_review_path),
            "--strict-exit",
        ]
    )
    assert exit_fail == 1
