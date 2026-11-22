"""Checker citations_resolve: verify cited sources exist and contain quoted claims.

Callers: BlindVerifier, CheckerRegistry, unit tests.
Constraints: Deterministic, offline-safe, read-only; zero runtime/app imports.
"""

from __future__ import annotations

import re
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

_WS_RE = re.compile(r"\s+")


def _norm(text: str) -> str:
    return _WS_RE.sub(" ", text).strip().lower()


def _resolve_path(raw: str, workspace_root: Path | None) -> Path:
    candidate = Path(raw)
    if candidate.is_absolute() or workspace_root is None:
        return candidate
    return workspace_root / candidate


def _load_source_text(ev: EvidenceRef, workspace_root: Path | None) -> str:
    if ev.snippet.strip():
        return ev.snippet
    if ev.path.strip():
        resolved = _resolve_path(ev.path.strip(), workspace_root)
        if resolved.is_file():
            return resolved.read_text(encoding="utf-8", errors="replace")
    return ""


class CitationsResolveChecker:
    """Verify citations match collected source evidence and quoted text appears in
    source."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="citations_resolve",
            risk=CheckerRisk.medium,
            est_cost_usd=Decimal("0"),
            timeout_s=10.0,
            description=(
                "Verify cited sources exist in evidence and contain the quoted text."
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
        """Match each citation against EvidenceRef sources and verify quoted text."""
        raw_citations = criterion.params.get("citations")
        if not isinstance(raw_citations, list) or not raw_citations:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason="No citations list provided in criterion params.",
                confidence=0.0,
            )

        by_url: dict[str, EvidenceRef] = {}
        by_path: dict[str, EvidenceRef] = {}
        by_id: dict[str, EvidenceRef] = {}
        for ev in evidence:
            if ev.source_url:
                by_url[ev.source_url.strip()] = ev
            if ev.path.strip():
                by_path[ev.path.strip()] = ev
            by_id[ev.id] = ev

        verified_refs: list[EvidenceRef] = []
        for idx, item in enumerate(raw_citations, start=1):
            if not isinstance(item, dict):
                continue
            source_url = str(item.get("source_url", "")).strip()
            source_path = str(item.get("path", "")).strip()
            ref_id = str(item.get("evidence_id", "")).strip()
            quote = str(item.get("quote", "")).strip()
            loc = source_url or source_path or f"citation:{idx}"

            matched_ev = (
                by_url.get(source_url) or by_path.get(source_path) or by_id.get(ref_id)
            )
            if matched_ev is None:
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.fail,
                    reason=f"Cited source '{loc}' not found in collected evidence.",
                    location=loc,
                    confidence=1.0,
                )

            if quote:
                source_text = _load_source_text(matched_ev, workspace_root)
                if not source_text:
                    return CheckResult(
                        criterion_id=criterion.id,
                        checker=self._meta.id,
                        outcome=CheckOutcome.uncertain,
                        reason=f"Source '{loc}' has no text content to verify quote.",
                        location=loc,
                        confidence=0.2,
                    )
                if _norm(quote) not in _norm(source_text):
                    return CheckResult(
                        criterion_id=criterion.id,
                        checker=self._meta.id,
                        outcome=CheckOutcome.fail,
                        reason=f"Quoted claim not found in source '{loc}'.",
                        location=loc,
                        evidence_refs=[matched_ev],
                        confidence=1.0,
                    )
            verified_refs.append(matched_ev)

        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.pass_,
            reason=f"All {len(raw_citations)} citation(s) resolved and verified.",
            evidence_refs=verified_refs,
            confidence=1.0,
        )


__all__ = ["CitationsResolveChecker"]
