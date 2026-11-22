"""Checker thai_text_quality: detect garbled Thai text, orphan marks, and register.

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

_THAI_CHAR_RE = re.compile(r"[\u0E00-\u0E7F]")
_MOJIBAKE_RE = re.compile(r"\ufffd|à¸|à¹|Ã[\x80-\xbf]")
# Orphan tone marks / above-below vowels not preceded by a Thai base consonant
_ORPHAN_MARK_RE = re.compile(
    r"(?:^|[^\u0E01-\u0E2E\u0E30-\u0E3A\u0E47-\u0E4E])([\u0E31\u0E34-\u0E3A\u0E47-\u0E4E])"
)
# Consecutive Thai tone marks (e.g. ไม้เอก + ไม้โท)
_DOUBLE_TONE_RE = re.compile(r"[\u0E48-\u0E4C]{2,}")
_INFORMAL_SLANG = ("555", "จ้า", "นะจ๊ะ", "อ่ะ", "ป่ะ", "ง่ะ", "เหอะ")


def _resolve_path(raw: str, workspace_root: Path | None) -> Path:
    candidate = Path(raw)
    if candidate.is_absolute() or workspace_root is None:
        return candidate
    return workspace_root / candidate


def _extract_text(
    criterion: CriteriaItem,
    evidence: Sequence[EvidenceRef],
    workspace_root: Path | None,
) -> tuple[str | None, str]:
    raw_text = criterion.params.get("text")
    if isinstance(raw_text, str):
        return raw_text, "text"
    raw_path = criterion.params.get("path")
    if isinstance(raw_path, str) and raw_path.strip():
        resolved = _resolve_path(raw_path.strip(), workspace_root)
        if resolved.is_file():
            return resolved.read_text(
                encoding="utf-8", errors="replace"
            ), raw_path.strip()
        return None, raw_path.strip()
    for ev in evidence:
        if ev.snippet.strip():
            return ev.snippet, ev.path.strip() or f"evidence:{ev.id}"
    return None, "text"


class ThaiTextQualityChecker:
    """Validate Thai text encoding, combining mark placement, and requested register."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="thai_text_quality",
            risk=CheckerRisk.low,
            est_cost_usd=Decimal("0"),
            timeout_s=5.0,
            description=(
                "Verify Thai text has no garbled characters, orphan marks, "
                "or wrong register."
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
        """Check Thai text for mojibake, invalid combining marks, and register."""
        text, source = _extract_text(criterion, evidence, workspace_root)
        if text is None:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason="No Thai text or readable file provided in params or evidence.",
                confidence=0.0,
            )

        mojibake = _MOJIBAKE_RE.search(text)
        if mojibake:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=(
                    f"Detected garbled/mojibake Thai sequence '{mojibake.group(0)}'."
                ),
                location=f"{source}:char:{mojibake.start()}",
                confidence=1.0,
            )

        orphan = _ORPHAN_MARK_RE.search(text)
        if orphan:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason="Detected orphan Thai tone/vowel mark without base consonant.",
                location=f"{source}:char:{orphan.start(1)}",
                confidence=1.0,
            )

        double_tone = _DOUBLE_TONE_RE.search(text)
        if double_tone:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason="Detected consecutive duplicate Thai tone marks.",
                location=f"{source}:char:{double_tone.start()}",
                confidence=1.0,
            )

        thai_count = len(_THAI_CHAR_RE.findall(text))
        raw_min = criterion.params.get("min_thai_chars", 1)
        min_thai = int(raw_min) if isinstance(raw_min, int | float) else 1
        if thai_count < min_thai:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=(
                    f"Thai character count {thai_count} is below minimum {min_thai}."
                ),
                location=source,
                confidence=1.0,
            )

        register = criterion.params.get("register")
        if register == "formal":
            for slang in _INFORMAL_SLANG:
                idx = text.find(slang)
                if idx != -1:
                    return CheckResult(
                        criterion_id=criterion.id,
                        checker=self._meta.id,
                        outcome=CheckOutcome.fail,
                        reason=(
                            f"Informal Thai expression '{slang}' found in formal "
                            f"register."
                        ),
                        location=f"{source}:char:{idx}",
                        confidence=1.0,
                    )

        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.pass_,
            reason=f"Thai text quality valid ({thai_count} Thai char(s)).",
            confidence=1.0,
        )


__all__ = ["ThaiTextQualityChecker"]
