"""Checker file_exists_nonempty: verify promised output files exist and are non-empty.

Callers: BlindVerifier, CheckerRegistry, unit tests.
Constraints: Deterministic, offline-safe, read-only; zero runtime/app imports.
"""

from __future__ import annotations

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


def _collect_targets(
    criterion: CriteriaItem,
    evidence: Sequence[EvidenceRef],
) -> list[str]:
    targets: list[str] = []
    single = criterion.params.get("path")
    if isinstance(single, str) and single.strip():
        targets.append(single.strip())
    many = criterion.params.get("paths")
    if isinstance(many, list):
        for item in many:
            if isinstance(item, str) and item.strip():
                targets.append(item.strip())
    if not targets:
        for ev in evidence:
            if ev.path.strip():
                targets.append(ev.path.strip())
    # Deduplicate preserving order
    return list(dict.fromkeys(targets))


class FileExistsNonemptyChecker:
    """Verify that promised files exist on disk and meet minimum byte size."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="file_exists_nonempty",
            risk=CheckerRisk.low,
            est_cost_usd=Decimal("0"),
            timeout_s=5.0,
            description="Verify promised output files exist and are non-empty.",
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
        """Check that all target files exist and have size >= min_bytes."""
        targets = _collect_targets(criterion, evidence)
        if not targets:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason="No target file paths provided in criterion params or evidence.",
                confidence=0.0,
            )

        raw_min = criterion.params.get("min_bytes", 1)
        min_bytes = int(raw_min) if isinstance(raw_min, int | float) else 1

        failures: list[tuple[str, str]] = []
        checked_refs: list[EvidenceRef] = []

        for raw_path in targets:
            resolved = _resolve_path(raw_path, workspace_root)
            if not resolved.exists():
                failures.append((raw_path, f"File does not exist: {raw_path}"))
                continue
            if not resolved.is_file():
                failures.append((raw_path, f"Path is not a regular file: {raw_path}"))
                continue
            size = resolved.stat().st_size
            if size < min_bytes:
                failures.append(
                    (
                        raw_path,
                        f"File {raw_path} is {size} bytes (< minimum {min_bytes} "
                        f"bytes).",
                    )
                )
                continue
            checked_refs.append(EvidenceRef(kind="file", path=raw_path, byte_size=size))

        if failures:
            first_loc, _ = failures[0]
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason="; ".join(msg for _, msg in failures[:3]),
                location=first_loc,
                evidence_refs=checked_refs,
                confidence=1.0,
            )

        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.pass_,
            reason=f"Verified {len(targets)} non-empty file(s).",
            evidence_refs=checked_refs,
            confidence=1.0,
        )


__all__ = ["FileExistsNonemptyChecker"]
