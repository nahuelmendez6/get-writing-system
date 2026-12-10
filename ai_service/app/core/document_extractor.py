"""Lightweight, PII-safe document extractor for curriculum ingestion (HW-AI-04).

Supports:
- Digital PDFs via ``pypdf`` (no Vision OCR / heavy native deps); flags pages with
  ``< 30`` extracted characters in ``suspected_scanned_pages`` for manual review.
- Word documents (``.docx``) via ``python-docx``, preserving heading/paragraph
  order and rendering tables as clean Markdown.
- Plain text / Markdown (``.txt``, ``.md``) with UTF-8 + ``latin-1`` fallback.

Every extracted text block is sanitized with ``PIISanitizer.sanitize(..., force=True)``
plus teacher-guide student-roster name redaction before leaving the service.
"""

from __future__ import annotations

import base64
import binascii
import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

from docx import Document as DocxDocument
from docx.document import Document as DocxDocumentType
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader

from app.core.exceptions import DocumentExtractionError
from app.core.sanitizer import PIISanitizer
from app.schemas.curriculum_ingest import (
    CurriculumDocumentInput,
    CurriculumDocumentRole,
    ExtractedFileSummary,
    ExtractionSummary,
)

ALLOWED_EXTENSIONS: Final[frozenset[str]] = frozenset({".pdf", ".docx", ".txt", ".md"})
MAX_FILE_BYTES: Final[int] = 15 * 1024 * 1024  # 15 MB per file
MAX_FILES: Final[int] = 10
MAX_TOTAL_BYTES: Final[int] = 40 * 1024 * 1024  # 40 MB per request
SCANNED_PAGE_CHAR_THRESHOLD: Final[int] = 30

# Roster table headers commonly found in real academy teacher guides / marks charts
_STUDENT_COL_HEADERS: Final[frozenset[str]] = frozenset(
    {
        "student",
        "students",
        "student name",
        "name",
        "pupil",
        "pupils",
        "learner",
        "learners",
        "alumno",
        "alumnos",
        "alumna",
        "alumnas",
        "nombre",
        "child",
        "children",
    }
)

# Inline roster labels in teacher guides (e.g. "Students: Ana, Carlos, Hugo")
_INLINE_ROSTER_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"(?im)^(\s*(?:students?|pupils?|alumnos?|alumnas?|class list|roster|grupo|group|"
    r"support\s+group|core\s+group|plus\s+group|teacher|profesor(?:a)?)\s*[:\-–]\s*)(.+)$"
)

# Parenthetical single-word teacher/student name in filename or heading (e.g. "(SOPHIE)")
_PAREN_NAME_PATTERN: Final[re.Pattern[str]] = re.compile(r"\(([A-Z][a-zA-Z]{2,20})\)")

# Words that look capitalized in tables/rosters but are pedagogical terms, never student names
_NON_NAME_TERMS: Final[frozenset[str]] = frozenset(
    {
        "unit",
        "term",
        "page",
        "pages",
        "week",
        "monday",
        "tuesday",
        "wednesday",
        "thursday",
        "friday",
        "saturday",
        "sunday",
        "support",
        "core",
        "plus",
        "low",
        "high",
        "mid",
        "mixed",
        "ability",
        "bridging",
        "module",
        "phonics",
        "booklet",
        "vocabulary",
        "grammar",
        "reading",
        "writing",
        "listening",
        "speaking",
        "movers",
        "starters",
        "flyers",
        "cambridge",
        "english",
        "british",
        "spanish",
        "total",
        "average",
        "marks",
        "score",
        "grade",
        "notes",
        "comment",
        "comments",
        "homework",
        "class",
        "lesson",
        "objective",
        "objectives",
        "activity",
        "activities",
        "warm",
        "cooler",
        "review",
        "revision",
        "test",
        "exam",
        "quiz",
        "get",
        "team",
        "student",
        "students",
        "teacher",
        "guide",
        "plan",
        "none",
        "all",
        "yes",
        "no",
        "n/a",
        "tbd",
        "date",
        "level",
        "band",
        "tier",
        "group",
    }
)


@dataclass
class ExtractedDocument:
    """Sanitized text and diagnostics for a single curriculum source file."""

    filename: str
    doc_role: CurriculumDocumentRole
    clean_text: str
    summary: ExtractedFileSummary
    warnings: list[str] = field(default_factory=list)


@dataclass
class ExtractionBatchResult:
    """Full sanitized extraction output for a curriculum ingestion request."""

    documents: list[ExtractedDocument]
    summary: ExtractionSummary
    warnings: list[str]


def _iter_docx_blocks(doc: DocxDocumentType) -> list[Paragraph | Table]:
    """Yield paragraphs and tables in document body order."""
    blocks: list[Paragraph | Table] = []
    body = doc.element.body
    if body is None:
        return blocks
    for child in body.iterchildren():
        if isinstance(child, CT_P):
            blocks.append(Paragraph(child, doc))
        elif isinstance(child, CT_Tbl):
            blocks.append(Table(child, doc))
    return blocks


def _looks_like_person_name_cell(cell_text: str) -> bool:
    """Heuristic check for a student/teacher name inside a roster table column."""
    cleaned = cell_text.strip()
    if not cleaned or len(cleaned) < 2 or len(cleaned) > 60:
        return False
    if any(ch.isdigit() for ch in cleaned):
        return False
    tokens = re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ'-]+", cleaned)
    if not tokens or len(tokens) > 4:
        return False
    lower_tokens = [t.lower() for t in tokens]
    if all(t in _NON_NAME_TERMS for t in lower_tokens):
        return False
    # At least one token starts uppercase (or all caps) and isn't a pedagogical keyword
    for tok in tokens:
        if tok.lower() not in _NON_NAME_TERMS and tok[0].isupper():
            return True
    return False


def _format_docx_table_markdown(
    table: Table,
    *,
    is_teacher_guide: bool,
) -> tuple[str, list[str]]:
    """Render a python-docx Table as clean Markdown and collect detected roster names."""
    rows_data: list[list[str]] = []
    for row in table.rows:
        cells = [
            " ".join(cell.text.replace("|", "/").split()).strip() for cell in row.cells
        ]
        if any(cells):
            rows_data.append(cells)

    if not rows_data:
        return "", []

    detected_names: list[str] = []
    student_col_indices: set[int] = set()
    header = rows_data[0]
    for idx, col in enumerate(header):
        norm = col.strip().lower()
        if norm in _STUDENT_COL_HEADERS or (
            is_teacher_guide
            and ("student" in norm or "alumno" in norm or norm == "name")
        ):
            student_col_indices.add(idx)

    # Also inspect data rows when teacher_guide has unnamed first column of names + marks/bands
    if is_teacher_guide and not student_col_indices and len(rows_data) >= 3:
        first_col_candidates = [
            r[0] for r in rows_data[1:] if r and _looks_like_person_name_cell(r[0])
        ]
        # If majority of rows have short person-like names in col 0 and numeric/band values elsewhere
        if len(first_col_candidates) >= max(2, int(0.6 * (len(rows_data) - 1))):
            other_cells = [c.lower() for r in rows_data[1:] for c in r[1:] if c.strip()]
            has_roster_signals = any(
                re.search(
                    r"\b(?:support|core|plus|low|high|mid|pass|fail|\d+/\d+|\d+%)\b", c
                )
                for c in other_cells
            )
            if has_roster_signals:
                student_col_indices.add(0)

    sanitized_rows: list[list[str]] = []
    for row_idx, row in enumerate(rows_data):
        new_row = list(row)
        if row_idx > 0 and student_col_indices:
            for col_idx in student_col_indices:
                if col_idx < len(new_row) and _looks_like_person_name_cell(
                    new_row[col_idx]
                ):
                    raw_name = new_row[col_idx].strip()
                    detected_names.append(raw_name)
                    # Also capture first name token if multi-word
                    first_tok = raw_name.split()[0]
                    if len(first_tok) >= 3 and first_tok.lower() not in _NON_NAME_TERMS:
                        detected_names.append(first_tok)
                    new_row[col_idx] = "[STUDENT_NAME_REDACTED]"
        sanitized_rows.append(new_row)

    col_count = max(len(r) for r in sanitized_rows)
    padded = [r + [""] * (col_count - len(r)) for r in sanitized_rows]

    md_lines = [
        "| " + " | ".join(padded[0]) + " |",
        "| " + " | ".join(["---"] * col_count) + " |",
    ]
    for row in padded[1:]:
        md_lines.append("| " + " | ".join(row) + " |")
    return "\n".join(md_lines), detected_names


def _redact_teacher_guide_inline_rosters(text: str) -> tuple[str, int, list[str]]:
    """Redact comma/bullet student name lists in teacher guides (e.g. 'Students: Leo, Mia')."""
    redacted_count = 0
    detected_names: list[str] = []

    def _replace_roster_line(match: re.Match[str]) -> str:
        nonlocal redacted_count
        prefix = match.group(1)
        rhs = match.group(2)
        parts = [p.strip() for p in re.split(r"[,;/]", rhs) if p.strip()]
        if not parts:
            return match.group(0)
        name_like = [p for p in parts if _looks_like_person_name_cell(p)]
        if name_like and len(name_like) >= max(1, len(parts) // 2):
            for name in name_like:
                detected_names.append(name)
                first = name.split()[0]
                if len(first) >= 3 and first.lower() not in _NON_NAME_TERMS:
                    detected_names.append(first)
                redacted_count += 1
            return f"{prefix}[STUDENT_LIST_REDACTED]"
        return match.group(0)

    updated = _INLINE_ROSTER_PATTERN.sub(_replace_roster_line, text)
    return updated, redacted_count, detected_names


def _extract_filename_person_hints(filename: str) -> list[str]:
    """Extract parenthetical person names from filenames like '(SOPHIE).docx'."""
    hints: list[str] = []
    stem = Path(filename).stem
    for match in _PAREN_NAME_PATTERN.finditer(stem):
        candidate = match.group(1).strip()
        if candidate.lower() not in _NON_NAME_TERMS and len(candidate) >= 3:
            hints.append(candidate)
    return hints


class DocumentExtractor:
    """Validates, extracts, and PII-sanitizes curriculum documents."""

    @staticmethod
    def _decode_base64(filename: str, content_base64: str) -> bytes:
        try:
            return base64.b64decode(content_base64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise DocumentExtractionError(
                message=f"El archivo '{filename}' contiene Base64 inválido.",
                details={"filename": filename},
            ) from exc

    @staticmethod
    def _validate_extension(filename: str) -> str:
        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            allowed_str = ", ".join(sorted(ALLOWED_EXTENSIONS))
            raise DocumentExtractionError(
                message=(
                    f"Extensión no permitida '{ext or '(sin extensión)'}' en "
                    f"'{filename}'. Permitidas: {allowed_str}."
                ),
                details={"filename": filename, "extension": ext},
            )
        return ext

    @classmethod
    def _extract_pdf(
        cls,
        filename: str,
        raw_bytes: bytes,
    ) -> tuple[str, int, list[int], list[str]]:
        try:
            reader = PdfReader(io.BytesIO(raw_bytes))
        except Exception as exc:
            raise DocumentExtractionError(
                message=f"No se pudo leer el PDF '{filename}': archivo dañado o no válido.",
                details={"filename": filename, "error": str(exc)},
            ) from exc

        page_count = len(reader.pages)
        if page_count == 0:
            raise DocumentExtractionError(
                message=f"El PDF '{filename}' no contiene páginas.",
                details={"filename": filename},
            )

        sections: list[str] = []
        suspected_scanned: list[int] = []
        for idx, page in enumerate(reader.pages, start=1):
            try:
                page_text = (page.extract_text() or "").strip()
            except Exception:
                page_text = ""
            non_ws_len = len(re.sub(r"\s+", "", page_text))
            if non_ws_len < SCANNED_PAGE_CHAR_THRESHOLD:
                suspected_scanned.append(idx)
            sections.append(f"--- Page {idx} ---\n{page_text}")

        warnings: list[str] = []
        if suspected_scanned:
            preview = ", ".join(str(p) for p in suspected_scanned[:15])
            suffix = (
                f" (+{len(suspected_scanned) - 15} más)"
                if len(suspected_scanned) > 15
                else ""
            )
            warnings.append(
                f"El PDF '{filename}' tiene {len(suspected_scanned)} de {page_count} "
                f"página(s) con menos de {SCANNED_PAGE_CHAR_THRESHOLD} caracteres "
                f"(páginas: {preview}{suffix}). Podrían ser páginas escaneadas o solo "
                "imágenes; revísalas manualmente en el borrador."
            )

        return "\n\n".join(sections), page_count, suspected_scanned, warnings

    @classmethod
    def _extract_docx(
        cls,
        filename: str,
        raw_bytes: bytes,
        *,
        is_teacher_guide: bool,
    ) -> tuple[str, int, list[str], list[str]]:
        try:
            doc = DocxDocument(io.BytesIO(raw_bytes))
        except Exception as exc:
            raise DocumentExtractionError(
                message=f"No se pudo leer el documento DOCX '{filename}': archivo dañado o no válido.",
                details={"filename": filename, "error": str(exc)},
            ) from exc

        lines: list[str] = []
        roster_names: list[str] = []
        for block in _iter_docx_blocks(doc):
            if isinstance(block, Paragraph):
                text = block.text.strip()
                if not text:
                    continue
                style_name = (block.style.name if block.style else "") or ""
                if style_name.lower().startswith("heading"):
                    level_match = re.search(r"(\d+)", style_name)
                    level = int(level_match.group(1)) if level_match else 2
                    hashes = "#" * max(1, min(level, 6))
                    lines.append(f"{hashes} {text}")
                else:
                    lines.append(text)
            else:
                table_md, names = _format_docx_table_markdown(
                    block, is_teacher_guide=is_teacher_guide
                )
                if table_md:
                    lines.append(table_md)
                roster_names.extend(names)

        full_text = "\n\n".join(lines)
        # Approximate page count for DOCX (~2500 chars/page, min 1)
        approx_pages = max(1, (len(full_text) // 2500) + 1) if full_text else 0
        warnings: list[str] = []
        if not full_text.strip():
            warnings.append(
                f"El documento DOCX '{filename}' no contiene texto extraíble."
            )
        return full_text, approx_pages, roster_names, warnings

    @classmethod
    def _extract_text(
        cls,
        filename: str,
        raw_bytes: bytes,
    ) -> tuple[str, int, list[str]]:
        try:
            decoded = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            decoded = raw_bytes.decode("latin-1", errors="replace")

        text = decoded.strip()
        warnings: list[str] = []
        if not text:
            warnings.append(f"El archivo de texto '{filename}' está vacío.")
        approx_pages = max(1, (len(text) // 2500) + 1) if text else 0
        return text, approx_pages, warnings

    @classmethod
    def extract_batch(
        cls,
        documents: list[CurriculumDocumentInput],
    ) -> ExtractionBatchResult:
        """Validate limits, extract text, and enforce mandatory PII sanitization."""
        if not documents:
            raise DocumentExtractionError(
                message="Debes adjuntar al menos 1 documento curricular."
            )
        if len(documents) > MAX_FILES:
            raise DocumentExtractionError(
                message=f"Se excedió el límite de {MAX_FILES} archivos por solicitud.",
                details={"file_count": len(documents), "max_files": MAX_FILES},
            )

        decoded_files: list[tuple[CurriculumDocumentInput, str, bytes]] = []
        total_bytes = 0
        for doc_input in documents:
            ext = cls._validate_extension(doc_input.filename)
            raw_bytes = cls._decode_base64(doc_input.filename, doc_input.content_base64)
            size_bytes = len(raw_bytes)
            if size_bytes == 0:
                raise DocumentExtractionError(
                    message=f"El archivo '{doc_input.filename}' está vacío.",
                    details={"filename": doc_input.filename},
                )
            if size_bytes > MAX_FILE_BYTES:
                raise DocumentExtractionError(
                    message=(
                        f"El archivo '{doc_input.filename}' ({size_bytes / (1024 * 1024):.1f} MB) "
                        f"supera el máximo permitido de {MAX_FILE_BYTES // (1024 * 1024)} MB."
                    ),
                    details={
                        "filename": doc_input.filename,
                        "size_bytes": size_bytes,
                        "max_file_bytes": MAX_FILE_BYTES,
                    },
                )
            total_bytes += size_bytes
            if total_bytes > MAX_TOTAL_BYTES:
                raise DocumentExtractionError(
                    message=(
                        f"El tamaño total de archivos supera el máximo de "
                        f"{MAX_TOTAL_BYTES // (1024 * 1024)} MB por solicitud."
                    ),
                    details={
                        "total_bytes": total_bytes,
                        "max_total_bytes": MAX_TOTAL_BYTES,
                    },
                )
            decoded_files.append((doc_input, ext, raw_bytes))

        extracted_docs: list[ExtractedDocument] = []
        all_warnings: list[str] = []
        suspected_scanned_map: dict[str, list[int]] = {}
        all_pii_types: set[str] = set()
        total_pages = 0
        total_chars = 0
        total_pii = 0

        for doc_input, ext, raw_bytes in decoded_files:
            is_teacher_guide = doc_input.doc_role == "teacher_guide"
            custom_entities: list[str] = _extract_filename_person_hints(
                doc_input.filename
            )
            suspected_scanned: list[int] = []
            file_warnings: list[str] = []

            if ext == ".pdf":
                raw_text, page_count, suspected_scanned, file_warnings = (
                    cls._extract_pdf(doc_input.filename, raw_bytes)
                )
            elif ext == ".docx":
                raw_text, page_count, roster_names, file_warnings = cls._extract_docx(
                    doc_input.filename,
                    raw_bytes,
                    is_teacher_guide=is_teacher_guide,
                )
                custom_entities.extend(roster_names)
            else:
                raw_text, page_count, file_warnings = cls._extract_text(
                    doc_input.filename, raw_bytes
                )

            extra_redactions = 0
            if is_teacher_guide:
                raw_text, extra_redactions, inline_names = (
                    _redact_teacher_guide_inline_rosters(raw_text)
                )
                custom_entities.extend(inline_names)

            # Mandatory PII sanitization (force=True regardless of global toggle)
            dedup_entities = sorted(
                {e.strip() for e in custom_entities if len(e.strip()) >= 3}
            )
            sanitization = PIISanitizer.sanitize(
                raw_text,
                custom_entities=dedup_entities or None,
                force=True,
            )
            clean_text = sanitization.clean_text
            pii_count = sanitization.pii_detected_count + extra_redactions
            pii_types = set(sanitization.pii_types)
            if extra_redactions > 0 or (
                "[STUDENT_NAME_REDACTED]" in clean_text
                and "STUDENT_NAME" not in pii_types
            ):
                pii_types.add("STUDENT_NAME")

            if suspected_scanned:
                suspected_scanned_map[doc_input.filename] = suspected_scanned

            file_summary = ExtractedFileSummary(
                filename=doc_input.filename,
                doc_role=doc_input.doc_role,
                size_bytes=len(raw_bytes),
                page_count=page_count,
                char_count=len(clean_text),
                suspected_scanned_pages=suspected_scanned,
                pii_redacted_count=pii_count,
                pii_types=sorted(pii_types),
            )
            extracted_docs.append(
                ExtractedDocument(
                    filename=doc_input.filename,
                    doc_role=doc_input.doc_role,
                    clean_text=clean_text,
                    summary=file_summary,
                    warnings=file_warnings,
                )
            )
            all_warnings.extend(file_warnings)
            all_pii_types.update(pii_types)
            total_pages += page_count
            total_chars += len(clean_text)
            total_pii += pii_count

        summary = ExtractionSummary(
            total_files=len(extracted_docs),
            total_pages=total_pages,
            total_chars=total_chars,
            suspected_scanned_pages=suspected_scanned_map,
            total_pii_redacted=total_pii,
            pii_types=sorted(all_pii_types),
            files=[doc.summary for doc in extracted_docs],
        )
        return ExtractionBatchResult(
            documents=extracted_docs,
            summary=summary,
            warnings=all_warnings,
        )


def serialize_extracted_batch_for_state(
    batch: ExtractionBatchResult,
) -> dict[str, Any]:
    """Convert ExtractionBatchResult into JSON-serializable LangGraph state entries."""
    return {
        "extracted_documents": [
            {
                "filename": doc.filename,
                "doc_role": doc.doc_role,
                "clean_text": doc.clean_text,
                "page_count": doc.summary.page_count,
                "char_count": doc.summary.char_count,
                "suspected_scanned_pages": doc.summary.suspected_scanned_pages,
            }
            for doc in batch.documents
        ],
        "extraction_summary": batch.summary.model_dump(mode="json"),
        "extraction_warnings": list(batch.warnings),
    }
