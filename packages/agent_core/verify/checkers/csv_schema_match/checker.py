"""Checker csv_schema_match: verify CSV schema, column types, and row integrity.

Callers: BlindVerifier, CheckerRegistry, unit tests.
Constraints: Deterministic, offline-safe, read-only; zero runtime/app imports.
"""

from __future__ import annotations

import csv
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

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


def _find_csv_path(
    criterion: CriteriaItem,
    evidence: Sequence[EvidenceRef],
) -> str | None:
    raw = criterion.params.get("path")
    if isinstance(raw, str) and raw.strip():
        return raw.strip()
    for ev in evidence:
        if ev.path.strip().lower().endswith(".csv"):
            return ev.path.strip()
    return None


def _matches_type(value: str, expected_type: str) -> bool:
    stripped = value.strip()
    if expected_type == "nonempty":
        return len(stripped) > 0
    if expected_type == "str":
        return True
    if expected_type == "int":
        try:
            int(stripped)
            return True
        except ValueError:
            return False
    if expected_type == "float":
        try:
            float(stripped)
            return True
        except ValueError:
            return False
    if expected_type == "bool":
        return stripped.lower() in {"true", "false", "0", "1", "yes", "no"}
    return True


class CsvSchemaMatchChecker:
    """Validate CSV headers, column types, row widths, and row count bounds."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="csv_schema_match",
            risk=CheckerRisk.low,
            est_cost_usd=Decimal("0"),
            timeout_s=10.0,
            description=(
                "Verify CSV matches required columns, types, and has no ragged rows."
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
        """Parse CSV read-only and verify schema, column types, and row integrity."""
        raw_path = _find_csv_path(criterion, evidence)
        if raw_path is None:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason="No CSV file path provided in criterion params or evidence.",
                confidence=0.0,
            )

        resolved = _resolve_path(raw_path, workspace_root)
        if not resolved.is_file():
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"CSV file not found: {raw_path}",
                location=raw_path,
                confidence=1.0,
            )

        try:
            raw_text = resolved.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"CSV '{raw_path}' is not valid UTF-8: {exc}",
                location=raw_path,
                confidence=1.0,
            )

        rows = list(csv.reader(raw_text.splitlines()))
        if not rows:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"CSV '{raw_path}' is empty.",
                location=f"{raw_path}:row:1",
                confidence=1.0,
            )

        header = [col.strip() for col in rows[0]]
        req_cols = criterion.params.get("required_columns")
        if isinstance(req_cols, list):
            missing = [c for c in req_cols if isinstance(c, str) and c not in header]
            if missing:
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.fail,
                    reason=f"Missing required CSV column(s): {', '.join(missing)}.",
                    location=f"{raw_path}:row:1",
                    confidence=1.0,
                )

        exact_cols = criterion.params.get("columns")
        if isinstance(exact_cols, list) and header != [str(c) for c in exact_cols]:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"CSV columns {header} do not match expected {exact_cols}.",
                location=f"{raw_path}:row:1",
                confidence=1.0,
            )

        col_types_raw = criterion.params.get("column_types")
        col_types: dict[str, str] = (
            {str(k): str(v) for k, v in col_types_raw.items()}
            if isinstance(col_types_raw, dict)
            else {}
        )
        col_index = {name: idx for idx, name in enumerate(header)}

        data_rows = rows[1:]
        for row_num, row in enumerate(data_rows, start=2):
            if len(row) != len(header):
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.fail,
                    reason=(
                        f"Broken row {row_num}: expected {len(header)} column(s), "
                        f"found {len(row)}."
                    ),
                    location=f"{raw_path}:row:{row_num}",
                    confidence=1.0,
                )
            for col_name, expected_t in col_types.items():
                idx = col_index.get(col_name)
                if idx is not None and not _matches_type(row[idx], expected_t):
                    return CheckResult(
                        criterion_id=criterion.id,
                        checker=self._meta.id,
                        outcome=CheckOutcome.fail,
                        reason=(
                            f"Type mismatch at row {row_num} column '{col_name}': "
                            f"'{row[idx]}' is not {expected_t}."
                        ),
                        location=f"{raw_path}:row:{row_num}:col:{col_name}",
                        confidence=1.0,
                    )

        min_rows = criterion.params.get("min_rows")
        if isinstance(min_rows, int) and len(data_rows) < min_rows:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Expected >= {min_rows} data row(s), found {len(data_rows)}.",
                location=raw_path,
                confidence=1.0,
            )

        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.pass_,
            reason=f"CSV valid: {len(header)} column(s), {len(data_rows)} data row(s).",
            evidence_refs=[EvidenceRef(kind="csv", path=raw_path)],
            confidence=1.0,
        )


__all__ = ["CsvSchemaMatchChecker"]
