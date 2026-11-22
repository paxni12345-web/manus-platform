"""Checker pdf_text_extractable: verify PDF opens, page count, and extractable text.

Callers: BlindVerifier, CheckerRegistry, unit tests.
Constraints: Deterministic, offline-safe, read-only; zero runtime/app imports.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

from pypdf import PdfReader

from packages.agent_core.verify.checker_registry import CheckerMeta
from packages.contracts.verify import (
    CheckerRisk,
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
)


def _resolve_path(raw: str, workspace_root: Path | None) -> Path:
    candidate = Path(raw)
    if candidate.is_absolute() or workspace_root is None:
        return candidate
    return workspace_root / candidate


def _as_int(value: object, default: int | None = None) -> int | None:
    if isinstance(value, int | float) and not isinstance(value, bool):
        return int(value)
    return default


def _find_pdf_path(
    criterion: CriteriaItem,
    evidence: Sequence[EvidenceRef],
) -> str | None:
    raw = criterion.params.get("path")
    if isinstance(raw, str) and raw.strip():
        return raw.strip()
    for ev in evidence:
        if ev.path.strip().lower().endswith(".pdf"):
            return ev.path.strip()
    return None


class PdfTextExtractableChecker:
    """Verify PDF readability, page count bounds, and non-empty extractable text."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="pdf_text_extractable",
            risk=CheckerRisk.low,
            est_cost_usd=Decimal("0"),
            timeout_s=10.0,
            description=(
                "Verify PDF opens, page count matches constraints, and text "
                "is extractable."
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
        """Extract PDF text and validate page count and character thresholds."""
        raw_path = _find_pdf_path(criterion, evidence)
        if raw_path is None:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason="No PDF file path provided in criterion params or evidence.",
                confidence=0.0,
            )

        resolved = _resolve_path(raw_path, workspace_root)
        if not resolved.is_file():
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"PDF file not found: {raw_path}",
                location=raw_path,
                confidence=1.0,
            )

        try:
            reader = PdfReader(str(resolved))
            page_texts = [page.extract_text() or "" for page in reader.pages]
        except Exception as exc:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Failed to read PDF '{raw_path}': {exc}",
                location=raw_path,
                confidence=1.0,
            )

        page_count = len(page_texts)
        exact_pages = _as_int(criterion.params.get("exact_pages"))
        min_pages = _as_int(criterion.params.get("min_pages"), 1)
        max_pages = _as_int(criterion.params.get("max_pages"))
        min_chars = _as_int(criterion.params.get("min_chars"), 1) or 1

        if exact_pages is not None and page_count != exact_pages:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Expected {exact_pages} page(s), found {page_count}.",
                location=f"{raw_path}:pages",
                confidence=1.0,
            )
        if min_pages is not None and page_count < min_pages:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Expected >= {min_pages} page(s), found {page_count}.",
                location=f"{raw_path}:pages",
                confidence=1.0,
            )
        if max_pages is not None and page_count > max_pages:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Expected <= {max_pages} page(s), found {page_count}.",
                location=f"{raw_path}:pages",
                confidence=1.0,
            )

        for idx, ptext in enumerate(page_texts, start=1):
            if "\ufffd" in ptext:
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.fail,
                    reason=f"Garbled replacement character found on page {idx}.",
                    location=f"{raw_path}:page:{idx}",
                    confidence=1.0,
                )

        combined = "\n".join(page_texts).strip()
        if len(combined) < min_chars:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=(
                    f"Extracted text length {len(combined)} is below minimum "
                    f"{min_chars}."
                ),
                location=f"{raw_path}:page:1",
                confidence=1.0,
            )

        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.pass_,
            reason=(
                f"PDF valid: {page_count} page(s), {len(combined)} extracted char(s)."
            ),
            evidence_refs=[EvidenceRef(kind="pdf", path=raw_path)],
            confidence=1.0,
        )


__all__ = ["PdfTextExtractableChecker"]
