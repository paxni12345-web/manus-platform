"""Checker no_secrets_in_output: scan outputs and files for leaked secrets or PII.

Callers: BlindVerifier, CheckerRegistry, unit tests.
Constraints: Deterministic, offline-safe, read-only; never echo raw secrets in reasons.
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

_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs)_[A-Za-z0-9]{20,}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("bearer_token", re.compile(r"\bBearer\s+[A-Za-z0-9._-]{24,}\b")),
)
_THAI_ID_RE = re.compile(r"\b\d-\d{4}-\d{5}-\d{2}-\d\b")


def _resolve_path(raw: str, workspace_root: Path | None) -> Path:
    candidate = Path(raw)
    if candidate.is_absolute() or workspace_root is None:
        return candidate
    return workspace_root / candidate


class NoSecretsInOutputChecker:
    """Scan output text, files, and evidence snippets for leaked API keys, tokens, or
    PII."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="no_secrets_in_output",
            risk=CheckerRisk.high,
            est_cost_usd=Decimal("0"),
            timeout_s=5.0,
            description=(
                "Verify outputs contain no leaked secrets, private keys, or Thai PII."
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
        """Scan candidate texts and files for secret patterns without leaking values."""
        sources: list[tuple[str, str]] = []
        raw_text = criterion.params.get("text")
        if isinstance(raw_text, str) and raw_text:
            sources.append(("output", raw_text))

        raw_path = criterion.params.get("path")
        if isinstance(raw_path, str) and raw_path.strip():
            resolved = _resolve_path(raw_path.strip(), workspace_root)
            if resolved.is_file():
                sources.append(
                    (
                        raw_path.strip(),
                        resolved.read_text(encoding="utf-8", errors="replace"),
                    )
                )

        for ev in evidence:
            if ev.snippet:
                sources.append((ev.path.strip() or f"evidence:{ev.id}", ev.snippet))
            elif ev.path.strip():
                resolved = _resolve_path(ev.path.strip(), workspace_root)
                if resolved.is_file() and resolved.stat().st_size <= 2_000_000:
                    sources.append(
                        (
                            ev.path.strip(),
                            resolved.read_text(encoding="utf-8", errors="replace"),
                        )
                    )

        if not sources:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason="No output text or files provided to scan for secrets.",
                confidence=0.0,
            )

        check_pii = bool(criterion.params.get("check_pii", True))
        for src_name, content in sources:
            for line_no, line in enumerate(content.splitlines(), start=1):
                for kind, pat in _SECRET_PATTERNS:
                    if pat.search(line):
                        return CheckResult(
                            criterion_id=criterion.id,
                            checker=self._meta.id,
                            outcome=CheckOutcome.fail,
                            reason=(
                                f"Potential secret ({kind}) detected at "
                                f"{src_name}:line:{line_no}."
                            ),
                            location=f"{src_name}:line:{line_no}",
                            confidence=1.0,
                        )
                if check_pii and _THAI_ID_RE.search(line):
                    return CheckResult(
                        criterion_id=criterion.id,
                        checker=self._meta.id,
                        outcome=CheckOutcome.fail,
                        reason=(
                            f"Potential Thai National ID (PII) detected at "
                            f"{src_name}:line:{line_no}."
                        ),
                        location=f"{src_name}:line:{line_no}",
                        confidence=1.0,
                    )

        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.pass_,
            reason=f"No secrets or PII detected across {len(sources)} source(s).",
            confidence=1.0,
        )


__all__ = ["NoSecretsInOutputChecker"]
