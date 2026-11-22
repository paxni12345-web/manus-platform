"""Checker docx_structure: verify DOCX structure, headings, tables, and Thai text.

Callers: BlindVerifier, CheckerRegistry, unit tests.
Constraints: Deterministic, offline-safe, read-only; zero runtime/app imports.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

from docx import Document

from packages.agent_core.verify.checker_registry import CheckerMeta
from packages.contracts.verify import (
    CheckerRisk,
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
)

_MOJIBAKE_RE = re.compile(r"\ufffd|à¸|à¹|Ã[\x80-\xbf]")


def _resolve_path(raw: str, workspace_root: Path | None) -> Path:
    candidate = Path(raw)
    if candidate.is_absolute() or workspace_root is None:
        return candidate
    return workspace_root / candidate


def _find_docx_path(
    criterion: CriteriaItem,
    evidence: Sequence[EvidenceRef],
) -> str | None:
    raw = criterion.params.get("path")
    if isinstance(raw, str) and raw.strip():
        return raw.strip()
    for ev in evidence:
        if ev.path.strip().lower().endswith(".docx"):
            return ev.path.strip()
    return None


def _as_int(value: object, default: int = 0) -> int:
    return (
        int(value)
        if isinstance(value, int | float) and not isinstance(value, bool)
        else default
    )


class DocxStructureChecker:
    """Validate DOCX readability, structure (headings/tables/images), and Thai
    encoding."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="docx_structure",
            risk=CheckerRisk.low,
            est_cost_usd=Decimal("0"),
            timeout_s=10.0,
            description=(
                "Validate DOCX opens, has expected headings/tables/images, "
                "and clean Thai text."
            ),
        )

    @property
    def meta(self) -> CheckerMeta:
        """Return immutable metadata for this checker."""
        return self._meta

    async def check(
        self,
        criterion: CriteriaItem,
        evidence: Sequence[EvidenceRef],
        workspace_root: Path | None = None,
    ) -> CheckResult:
        """Inspect DOCX document structure and encoding without modifying the file."""
        raw_path = _find_docx_path(criterion, evidence)
        if raw_path is None:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason="No DOCX file path provided in criterion params or evidence.",
                confidence=0.0,
            )

        resolved = _resolve_path(raw_path, workspace_root)
        if not resolved.is_file():
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"DOCX file not found: {raw_path}",
                location=raw_path,
                confidence=1.0,
            )

        try:
            doc = Document(str(resolved))
        except Exception as exc:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Failed to open DOCX '{raw_path}': {exc}",
                location=raw_path,
                confidence=1.0,
            )

        headings: list[str] = []
        all_texts: list[tuple[str, str]] = []
        for idx, para in enumerate(doc.paragraphs, start=1):
            text = para.text.strip()
            if not text:
                continue
            all_texts.append((f"{raw_path}:paragraph:{idx}", text))
            style_name = (
                para.style.name if para.style is not None and para.style.name else ""
            )
            if style_name.lower().startswith("heading"):
                headings.append(text)

        for t_idx, table in enumerate(doc.tables, start=1):
            for r_idx, row in enumerate(table.rows, start=1):
                for c_idx, cell in enumerate(row.cells, start=1):
                    cell_text = cell.text.strip()
                    if cell_text:
                        all_texts.append(
                            (f"{raw_path}:table:{t_idx}:r{r_idx}c{c_idx}", cell_text)
                        )

        min_headings = _as_int(criterion.params.get("min_headings"), 0)
        min_tables = _as_int(criterion.params.get("min_tables"), 0)
        min_images = _as_int(criterion.params.get("min_images"), 0)
        check_thai = bool(criterion.params.get("check_thai", True))

        if len(headings) < min_headings:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Expected >= {min_headings} heading(s), found {len(headings)}.",
                location=f"{raw_path}:headings",
                confidence=1.0,
            )

        req_headings = criterion.params.get("required_headings")
        if isinstance(req_headings, list):
            lowered = [h.lower() for h in headings]
            for req in req_headings:
                if isinstance(req, str) and not any(req.lower() in h for h in lowered):
                    return CheckResult(
                        criterion_id=criterion.id,
                        checker=self._meta.id,
                        outcome=CheckOutcome.fail,
                        reason=f"Required heading '{req}' not found in DOCX.",
                        location=f"{raw_path}:headings",
                        confidence=1.0,
                    )

        if len(doc.tables) < min_tables:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Expected >= {min_tables} table(s), found {len(doc.tables)}.",
                location=f"{raw_path}:tables",
                confidence=1.0,
            )

        image_count = len(doc.inline_shapes)
        if image_count < min_images:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Expected >= {min_images} image(s), found {image_count}.",
                location=f"{raw_path}:images",
                confidence=1.0,
            )

        if check_thai:
            for loc, text in all_texts:
                if _MOJIBAKE_RE.search(text):
                    return CheckResult(
                        criterion_id=criterion.id,
                        checker=self._meta.id,
                        outcome=CheckOutcome.fail,
                        reason=f"Detected garbled/mojibake text at {loc}.",
                        location=loc,
                        confidence=1.0,
                    )

        if not all_texts:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"DOCX '{raw_path}' contains no readable text.",
                location=raw_path,
                confidence=1.0,
            )

        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.pass_,
            reason=(
                f"DOCX valid: {len(headings)} heading(s), "
                f"{len(doc.tables)} table(s), {image_count} image(s)."
            ),
            evidence_refs=[EvidenceRef(kind="docx", path=raw_path)],
            confidence=1.0,
        )


__all__ = ["DocxStructureChecker"]
