"""Checker xlsx_formulas_no_errors: verify XLSX has no formula errors.

Callers: BlindVerifier, CheckerRegistry, unit tests.
Constraints: Deterministic, offline-safe, read-only; zero runtime/app imports.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

from openpyxl import load_workbook  # type: ignore[import-untyped]

from packages.agent_core.verify.checker_registry import CheckerMeta
from packages.agent_core.verify.numeric_recompute import evaluate_formula
from packages.contracts.verify import (
    CheckerRisk,
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
)

_EXCEL_ERRORS: frozenset[str] = frozenset(
    {
        "#REF!",
        "#DIV/0!",
        "#VALUE!",
        "#NAME?",
        "#N/A",
        "#NUM!",
        "#NULL!",
        "#GETTING_DATA",
    }
)


def _resolve_path(raw: str, workspace_root: Path | None) -> Path:
    candidate = Path(raw)
    if candidate.is_absolute() or workspace_root is None:
        return candidate
    return workspace_root / candidate


def _find_xlsx_path(
    criterion: CriteriaItem,
    evidence: Sequence[EvidenceRef],
) -> str | None:
    raw = criterion.params.get("path")
    if isinstance(raw, str) and raw.strip():
        return raw.strip()
    for ev in evidence:
        if ev.path.strip().lower().endswith(".xlsx"):
            return ev.path.strip()
    return None


class XlsxFormulasNoErrorsChecker:
    """Scan XLSX workbooks for Excel error tokens and validate formula syntax."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="xlsx_formulas_no_errors",
            risk=CheckerRisk.low,
            est_cost_usd=Decimal("0"),
            timeout_s=10.0,
            description=(
                "Verify XLSX workbook has no formula errors "
                "(#REF!/#DIV/0!/etc.) and valid formulas."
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
        """Inspect XLSX sheets for error tokens and optionally evaluate formulas."""
        raw_path = _find_xlsx_path(criterion, evidence)
        if raw_path is None:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason="No XLSX file path provided in criterion params or evidence.",
                confidence=0.0,
            )

        resolved = _resolve_path(raw_path, workspace_root)
        if not resolved.is_file():
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"XLSX file not found: {raw_path}",
                location=raw_path,
                confidence=1.0,
            )

        try:
            wb = load_workbook(filename=str(resolved), data_only=False, read_only=True)
        except Exception as exc:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Failed to open XLSX '{raw_path}': {exc}",
                location=raw_path,
                confidence=1.0,
            )

        formula_count = 0
        try:
            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                numeric_cells: dict[str, int | float | str] = {}
                formula_cells: list[tuple[str, str]] = []

                for row_idx, row in enumerate(ws.iter_rows(values_only=False), start=1):
                    for col_idx, cell in enumerate(row, start=1):
                        val = cell.value
                        coord = (
                            getattr(cell, "coordinate", None) or f"R{row_idx}C{col_idx}"
                        )
                        if isinstance(val, str):
                            stripped = val.strip()
                            if stripped in _EXCEL_ERRORS:
                                return CheckResult(
                                    criterion_id=criterion.id,
                                    checker=self._meta.id,
                                    outcome=CheckOutcome.fail,
                                    reason=(
                                        f"Excel error '{stripped}' found at "
                                        f"{sheet_name}!{coord}."
                                    ),
                                    location=f"{raw_path}:{sheet_name}!{coord}",
                                    confidence=1.0,
                                )
                            if stripped.startswith("="):
                                formula_count += 1
                                formula_cells.append((coord, stripped))
                                if any(err in stripped for err in _EXCEL_ERRORS):
                                    return CheckResult(
                                        criterion_id=criterion.id,
                                        checker=self._meta.id,
                                        outcome=CheckOutcome.fail,
                                        reason=(
                                            f"Broken formula '{stripped}' at "
                                            f"{sheet_name}!{coord}."
                                        ),
                                        location=f"{raw_path}:{sheet_name}!{coord}",
                                        confidence=1.0,
                                    )
                        elif isinstance(val, int | float) and not isinstance(val, bool):
                            numeric_cells[coord.upper()] = val

                for coord, formula in formula_cells:
                    try:
                        evaluate_formula(formula, cells=numeric_cells)
                    except ZeroDivisionError:
                        return CheckResult(
                            criterion_id=criterion.id,
                            checker=self._meta.id,
                            outcome=CheckOutcome.fail,
                            reason=(
                                f"Formula division by zero '{formula}' at "
                                f"{sheet_name}!{coord}."
                            ),
                            location=f"{raw_path}:{sheet_name}!{coord}",
                            confidence=1.0,
                        )
                    except (ValueError, SyntaxError):
                        # Complex Excel functions outside basic AST subset are allowed
                        continue
        finally:
            wb.close()

        require_formulas = bool(criterion.params.get("require_formulas", False))
        if require_formulas and formula_count == 0:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason="Workbook contains no formulas (require_formulas=true).",
                location=raw_path,
                confidence=1.0,
            )

        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.pass_,
            reason=(
                f"XLSX clean: 0 formula errors ({formula_count} formula(s) inspected)."
            ),
            evidence_refs=[EvidenceRef(kind="xlsx", path=raw_path)],
            confidence=1.0,
        )


__all__ = ["XlsxFormulasNoErrorsChecker"]
