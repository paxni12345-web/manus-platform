"""White-label branding guard to prevent impersonation and prohibited terms."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum


class BrandingDecision(StrEnum):
    """Outcome of automated white-label branding screening."""

    approved = "approved"
    human_review = "human_review"
    rejected = "rejected"


_PROTECTED_BRANDS: tuple[str, ...] = (
    "manus",
    "google",
    "openai",
    "anthropic",
    "microsoft",
    "amazon",
    "apple",
    "stripe",
)

_PROHIBITED_TERMS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bofficial\s+government\b", re.I),
    re.compile(r"\bbank\s+of\s+thailand\b", re.I),
    re.compile(r"\bguaranteed\s+returns\b", re.I),
)


@dataclass(frozen=True)
class BrandingCheckResult:
    """Result of screening a partner's white-label brand name and sender info."""

    decision: BrandingDecision
    reasons: tuple[str, ...]


def screen_white_label_branding(
    *, brand_name: str, sender_email: str | None = None
) -> BrandingCheckResult:
    """Screen brand_name and sender_email for impersonation or prohibited claims."""
    reasons: list[str] = []
    lowered = brand_name.strip().lower()
    email_lower = (sender_email or "").strip().lower()

    for pattern in _PROHIBITED_TERMS:
        if pattern.search(lowered):
            reasons.append(f"Prohibited claim matched: {pattern.pattern}")

    if reasons:
        return BrandingCheckResult(
            decision=BrandingDecision.rejected, reasons=tuple(reasons)
        )

    for protected in _PROTECTED_BRANDS:
        if protected in lowered or protected in email_lower:
            reasons.append(
                f"Potential impersonation of '{protected}'; requires human review"
            )

    if reasons:
        return BrandingCheckResult(
            decision=BrandingDecision.human_review, reasons=tuple(reasons)
        )

    return BrandingCheckResult(decision=BrandingDecision.approved, reasons=())
