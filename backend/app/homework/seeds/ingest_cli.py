"""CLI for automated curriculum ingestion & DB export (Camino 1 — HW-DATA-02).

Examples:
    python -m app.homework.seeds.ingest_cli \\
      --source-dir ../docs/curriculum-sources/get3 \\
      --code GET_3 --name "GET 3" --age-min 8 --age-max 9 --cefr A1 \\
      --out app/homework/seeds/get3_draft.json --mock

    python -m app.homework.seeds.ingest_cli \\
      --export-profile GET_3 --out app/homework/seeds/get3_curriculum.json
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.homework.ai_client import (
    CurriculumIngestAIClientProtocol,
    HomeworkAIServiceClient,
    HomeworkAIServiceError,
)
from app.homework.ingestion_schemas import (
    CurriculumDocumentInput,
    CurriculumDocumentRole,
    CurriculumIngestAIRequest,
)
from app.homework.ingestion_service import (
    ALLOWED_EXTENSIONS,
    MAX_FILE_BYTES,
    MAX_FILES,
    MAX_TOTAL_BYTES,
    CurriculumIngestionService,
    classify_document_role,
)
from app.homework.seeds.loader import load_curriculum_seed, parse_seed_file
from app.homework.seeds.schema import (
    AllowedArchetype,
    CurriculumProfileSeedSchema,
    CurriculumSeedSchema,
)

VALID_ROLES: frozenset[str] = frozenset(
    {"booklet", "bridging", "phonics", "teacher_guide", "syllabus", "other"}
)


def _default_archetypes_for_age(age_max: int) -> list[AllowedArchetype]:
    base = [
        AllowedArchetype.MULTIPLE_CHOICE,
        AllowedArchetype.DIALOGUE_RESPONSE,
        AllowedArchetype.FILL_BLANK_BANK,
        AllowedArchetype.WORD_UNSCRAMBLE,
        AllowedArchetype.BUCKET_SORT,
        AllowedArchetype.SHORT_TEXT_CLOZE,
    ]
    if age_max <= 8:
        base.append(AllowedArchetype.PHONICS_SOUND_MATCH)
    return base


def _parse_manual_file_spec(spec: str) -> tuple[Path, CurriculumDocumentRole]:
    """Parse ``path/to/file.pdf[:role]`` into (Path, doc_role)."""
    if ":" in spec:
        maybe_path, maybe_role = spec.rsplit(":", 1)
        if maybe_role.strip().lower() in VALID_ROLES:
            role_str = maybe_role.strip().lower()
            return Path(maybe_path), role_str  # type: ignore[return-value]
    path = Path(spec)
    return path, classify_document_role(path.name)


def collect_source_documents(
    *,
    source_dir: Path | None,
    explicit_files: Sequence[str],
) -> list[CurriculumDocumentInput]:
    """Discover, validate, and Base64-encode source curriculum documents."""
    candidates: list[tuple[Path, CurriculumDocumentRole]] = []

    if source_dir is not None:
        resolved_dir = source_dir.expanduser()
        if not resolved_dir.exists() or not resolved_dir.is_dir():
            raise FileNotFoundError(f"Source directory not found: {resolved_dir}")
        for entry in sorted(resolved_dir.iterdir()):
            if entry.is_file() and entry.suffix.lower() in ALLOWED_EXTENSIONS:
                candidates.append((entry, classify_document_role(entry.name)))

    for spec in explicit_files:
        file_path, role = _parse_manual_file_spec(spec)
        resolved = file_path.expanduser()
        if not resolved.exists() or not resolved.is_file():
            raise FileNotFoundError(f"Source file not found: {resolved}")
        if resolved.suffix.lower() not in ALLOWED_EXTENSIONS:
            allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
            raise ValueError(
                f"Unsupported file extension in '{resolved.name}'. Allowed: {allowed}"
            )
        candidates.append((resolved, role))

    # Deduplicate by resolved path while preserving order
    deduped: list[tuple[Path, CurriculumDocumentRole]] = []
    seen_paths: set[Path] = set()
    for path, role in candidates:
        real = path.resolve()
        if real not in seen_paths:
            seen_paths.add(real)
            deduped.append((real, role))

    if not deduped:
        raise ValueError(
            "No supported curriculum documents (.pdf, .docx, .txt, .md) found."
        )
    if len(deduped) > MAX_FILES:
        raise ValueError(f"Too many files ({len(deduped)}); maximum is {MAX_FILES}.")

    total_bytes = 0
    docs: list[CurriculumDocumentInput] = []
    for path, role in deduped:
        raw = path.read_bytes()
        size = len(raw)
        if size == 0:
            raise ValueError(f"File is empty: {path.name}")
        if size > MAX_FILE_BYTES:
            raise ValueError(
                f"File '{path.name}' exceeds maximum size of "
                f"{MAX_FILE_BYTES // (1024 * 1024)} MB."
            )
        total_bytes += size
        if total_bytes > MAX_TOTAL_BYTES:
            raise ValueError(
                f"Total payload exceeds {MAX_TOTAL_BYTES // (1024 * 1024)} MB."
            )
        docs.append(
            CurriculumDocumentInput(
                filename=path.name,
                content_base64=base64.b64encode(raw).decode("ascii"),
                doc_role=role,
            )
        )
    return docs


def build_arg_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser for ``app.homework.seeds.ingest_cli``."""
    parser = argparse.ArgumentParser(
        prog="python -m app.homework.seeds.ingest_cli",
        description=(
            "Ingest academy curriculum documents (PDF/DOCX/TXT/MD) into a validated "
            "CurriculumSeedSchema v1.0 JSON file, optionally load to DB, or export "
            "an existing DB profile back to JSON."
        ),
    )

    # Mode A: Export from DB
    parser.add_argument(
        "--export-profile",
        type=str,
        default=None,
        help="Export an existing profile code from DB (e.g. GET_3) to --out JSON.",
    )

    # Mode B: Ingest from source documents
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=None,
        help="Folder containing curriculum PDFs/DOCX/TXT/MD files.",
    )
    parser.add_argument(
        "--file",
        action="append",
        default=[],
        help=(
            "Explicit file with optional role suffix: path/to/doc.pdf:booklet "
            "(repeatable; roles: booklet, bridging, phonics, teacher_guide, "
            "syllabus, other)."
        ),
    )
    parser.add_argument(
        "--merge-existing",
        type=Path,
        default=None,
        help="Existing CurriculumSeedSchema JSON to preserve unit/item codes.",
    )

    # Profile metadata flags
    parser.add_argument("--code", type=str, default=None, help="Profile code (GET_2).")
    parser.add_argument("--name", type=str, default=None, help="Profile display name.")
    parser.add_argument("--age-min", type=int, default=None, help="Minimum age.")
    parser.add_argument("--age-max", type=int, default=None, help="Maximum age.")
    parser.add_argument("--cefr", type=str, default=None, help="CEFR level (Pre-A1).")
    parser.add_argument(
        "--session-minutes",
        type=int,
        default=None,
        help="Target session minutes (default: 10).",
    )
    parser.add_argument(
        "--daily-exercises",
        type=int,
        default=None,
        help="Exercises per daily pack (default: 7).",
    )
    parser.add_argument(
        "--friday-exercises",
        type=int,
        default=None,
        help="Exercises per Friday Mini-Quiz (default: 10).",
    )
    parser.add_argument(
        "--archetypes",
        type=str,
        default=None,
        help="Comma-separated allowed archetypes (optional).",
    )
    parser.add_argument(
        "--tone-guidelines",
        type=str,
        default=None,
        help="Optional British English & age-appropriate tone guidelines.",
    )
    parser.add_argument(
        "--instructions",
        type=str,
        default=None,
        help="Optional extra structuring instructions for the AI.",
    )

    # Output & execution flags
    parser.add_argument(
        "--out",
        required=True,
        type=Path,
        help="Destination path for the validated CurriculumSeedSchema JSON file.",
    )
    parser.add_argument(
        "--load",
        action="store_true",
        help="After validating --out with parse_seed_file(), load idempotently to DB.",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Run in deterministic offline mock mode (0 tokens, no API key needed).",
    )
    parser.add_argument(
        "--ai-service-url",
        type=str,
        default=None,
        help="Override AI_SERVICE_URL (defaults to settings.AI_SERVICE_URL).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=120.0,
        help="HTTP timeout in seconds when calling ai_service (default: 120).",
    )
    return parser


def _write_seed_json(out_path: Path, seed: CurriculumSeedSchema) -> Path:
    resolved = out_path.expanduser()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(
        seed.model_dump(mode="json"),
        indent=2,
        ensure_ascii=False,
    )
    resolved.write_text(rendered + "\n", encoding="utf-8")
    return resolved


def _resolve_profile_metadata(
    args: argparse.Namespace,
    existing_seed: CurriculumSeedSchema | None,
) -> CurriculumProfileSeedSchema:
    base = existing_seed.profile if existing_seed is not None else None

    code = args.code or (base.code if base else None)
    name = args.name or (base.name if base else None)
    age_min = (
        args.age_min if args.age_min is not None else (base.age_min if base else None)
    )
    age_max = (
        args.age_max if args.age_max is not None else (base.age_max if base else None)
    )
    cefr = args.cefr or (base.cefr_level if base else None)

    missing = [
        flag
        for flag, val in [
            ("--code", code),
            ("--name", name),
            ("--age-min", age_min),
            ("--age-max", age_max),
            ("--cefr", cefr),
        ]
        if val is None
    ]
    if missing:
        raise ValueError(
            "Missing required profile metadata flags (or pass --merge-existing): "
            + ", ".join(missing)
        )

    assert code is not None and name is not None
    assert age_min is not None and age_max is not None and cefr is not None

    if args.archetypes:
        archetypes = [
            AllowedArchetype(a.strip()) for a in args.archetypes.split(",") if a.strip()
        ]
    elif base is not None:
        archetypes = list(base.allowed_archetypes)
    else:
        archetypes = _default_archetypes_for_age(age_max)

    return CurriculumProfileSeedSchema(
        code=code,
        name=name,
        age_min=age_min,
        age_max=age_max,
        cefr_level=cefr,
        session_minutes_target=(
            args.session_minutes
            if args.session_minutes is not None
            else (base.session_minutes_target if base else 10)
        ),
        exercises_per_daily_pack=(
            args.daily_exercises
            if args.daily_exercises is not None
            else (base.exercises_per_daily_pack if base else 7)
        ),
        exercises_per_friday_quiz=(
            args.friday_exercises
            if args.friday_exercises is not None
            else (base.exercises_per_friday_quiz if base else 10)
        ),
        allowed_archetypes=archetypes,
        band_defaults=dict(base.band_defaults) if base else {},
        tone_guidelines=(
            args.tone_guidelines
            if args.tone_guidelines is not None
            else (
                base.tone_guidelines
                if base
                else "Warm, encouraging British English suitable for young learners."
            )
        ),
    )


async def run_ingest_cli_async(
    args: argparse.Namespace,
    *,
    ai_client: CurriculumIngestAIClientProtocol | None = None,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
) -> tuple[int, str]:
    """Execute CLI export or ingestion workflow and return ``(exit_code, report)``."""
    # Mode A: Export from DB
    if args.export_profile:
        if session_factory is None:
            from app.core.database import AsyncSessionLocal

            session_factory = AsyncSessionLocal
        try:
            async with session_factory() as session:
                seed = await CurriculumIngestionService.export_profile_as_seed_schema(
                    session,
                    profile_code=args.export_profile,
                )
            written = _write_seed_json(args.out, seed)
            parse_seed_file(written)
            total_units = len(seed.units)
            total_items = sum(len(u.items) for u in seed.units)
            return (
                0,
                f"EXPORT OK: profile='{seed.profile.code}' "
                f"({total_units} units, {total_items} items) -> {written}",
            )
        except Exception as exc:
            return 1, f"ERROR: Export failed: {exc}"

    # Mode B: Ingest source documents
    existing_seed: CurriculumSeedSchema | None = None
    if args.merge_existing is not None:
        try:
            existing_seed = parse_seed_file(args.merge_existing)
        except Exception as exc:
            return 1, f"ERROR: Failed to read --merge-existing file: {exc}"

    try:
        profile_schema = _resolve_profile_metadata(args, existing_seed)
        documents = collect_source_documents(
            source_dir=args.source_dir,
            explicit_files=args.file or [],
        )
    except (FileNotFoundError, ValueError, ValidationError) as exc:
        return 1, f"ERROR: {exc}"

    request = CurriculumIngestAIRequest(
        profile=profile_schema,
        documents=documents,
        existing_curriculum_json=(
            existing_seed.model_dump(mode="json") if existing_seed is not None else None
        ),
        additional_instructions=args.instructions,
        use_mock=bool(args.mock),
    )

    client = ai_client or HomeworkAIServiceClient(
        base_url=args.ai_service_url or settings.AI_SERVICE_URL,
        timeout_seconds=float(args.timeout),
    )

    try:
        response = await client.ingest_curriculum(
            request,
            timeout_seconds=float(args.timeout),
        )
    except HomeworkAIServiceError as exc:
        return 1, f"ERROR: AI ingestion failed: {exc.message}"
    except Exception as exc:
        return 1, f"ERROR: Unexpected ingestion failure: {exc}"

    written = _write_seed_json(args.out, response.seed_json)

    # Re-validate written file with loader's parse_seed_file() for 100% guarantee
    try:
        validated_seed = parse_seed_file(written)
    except Exception as exc:
        return 1, f"ERROR: Generated JSON failed parse_seed_file(): {exc}"

    ext = response.extraction_summary
    usage = response.token_usage
    total_units = len(validated_seed.units)
    total_items = sum(len(u.items) for u in validated_seed.units)

    lines = [
        f"INGEST OK: profile='{validated_seed.profile.code}' -> {written}",
        (
            f"  Files processed : {ext.total_files} "
            f"(pages={ext.total_pages}, chars={ext.total_chars}, "
            f"pii_redacted={ext.total_pii_redacted})"
        ),
        f"  Structure       : {total_units} units, {total_items} items",
        (
            f"  Model & Cost    : {response.model_used} | "
            f"tokens={usage.total_tokens} "
            f"(in={usage.input_tokens}, out={usage.output_tokens}) | "
            f"cost=${usage.estimated_cost_usd:.6f} (€{usage.estimated_cost_eur:.6f})"
        ),
    ]
    if ext.suspected_scanned_pages:
        lines.append(
            f"  Suspected scanned pages: {json.dumps(ext.suspected_scanned_pages)}"
        )
    if response.warnings:
        lines.append(f"  Warnings ({len(response.warnings)}):")
        for warning in response.warnings:
            lines.append(f"    - {warning}")
    lines.append(f"  parse_seed_file : OK (schema v{validated_seed.schema_version})")

    if args.load:
        if session_factory is None:
            from app.core.database import AsyncSessionLocal

            session_factory = AsyncSessionLocal
        try:
            async with session_factory() as session:
                report = await load_curriculum_seed(session, validated_seed)
                await session.commit()
            lines.append(
                f"  DB LOADED       : profile='{report.profile_code}' "
                f"({report.profile_action}) | "
                f"units: +{report.units_created} ~{report.units_updated} "
                f"={report.units_unchanged} | "
                f"items: +{report.items_created} ~{report.items_updated} "
                f"={report.items_unchanged}"
            )
        except Exception as exc:
            return 1, "\n".join(lines) + f"\nERROR: Database load failed: {exc}"

    return 0, "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for ``python -m app.homework.seeds.ingest_cli``."""
    parser = build_arg_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    exit_code, message = asyncio.run(run_ingest_cli_async(args))
    stream = sys.stdout if exit_code == 0 else sys.stderr
    print(message, file=stream)
    return exit_code


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
