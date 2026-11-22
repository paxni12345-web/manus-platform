"""Cost-saving advisor with explicit quality trade-offs and safety guardrails.

Callers: quote_before_run, API cost_estimates router, Web SavingsTips.
Constraints: Never recommends weakening security, sandbox, or verification checks.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

from packages.contracts.costplan import CostEstimate, SavingsTip

_USD_QUANTUM: Final[Decimal] = Decimal("0.000001")
_UNSAFE_KEYWORDS: Final[tuple[str, ...]] = (
    "skip_verify",
    "disable_verify",
    "bypass_security",
    "disable_sandbox",
    "skip_approval",
    "weaken_security",
)


@dataclass(frozen=True, slots=True)
class SavingsCandidate:
    """Candidate optimization evaluated before surfacing to the user."""

    id: str
    title: str
    estimated_savings_usd: Decimal
    tradeoff: str
    affects_security_or_verify: bool = False


def _is_safe_candidate(candidate: SavingsCandidate) -> bool:
    if candidate.affects_security_or_verify:
        return False
    lowered = f"{candidate.id} {candidate.title} {candidate.tradeoff}".lower()
    return not any(kw in lowered for kw in _UNSAFE_KEYWORDS)


def advise_savings(
    estimate: CostEstimate,
    candidates: Sequence[SavingsCandidate] | None = None,
) -> list[SavingsTip]:
    """Return safe, actionable SavingsTips for an estimate."""
    pool: list[SavingsCandidate]
    if candidates is not None:
        pool = list(candidates)
    else:
        likely = estimate.likely_usd
        pool = [
            SavingsCandidate(
                id="use_prompt_cache",
                title="Reuse prompt cache across repeated context",
                estimated_savings_usd=(likely * Decimal("0.15")).quantize(
                    _USD_QUANTUM, rounding=ROUND_HALF_UP
                ),
                tradeoff="Minimal quality impact; requires stable prefix.",
            ),
            SavingsCandidate(
                id="cheaper_model_easy_steps",
                title="Use lighter model for extraction and summarization steps",
                estimated_savings_usd=(likely * Decimal("0.20")).quantize(
                    _USD_QUANTUM, rounding=ROUND_HALF_UP
                ),
                tradeoff="Slightly less nuanced prose on routine sub-steps.",
            ),
            SavingsCandidate(
                id="limit_revision_rounds",
                title="Cap iterative polish rounds to 2 passes",
                estimated_savings_usd=(likely * Decimal("0.10")).quantize(
                    _USD_QUANTUM, rounding=ROUND_HALF_UP
                ),
                tradeoff="Fewer stylistic refinements; core facts unchanged.",
            ),
        ]

    tips: list[SavingsTip] = []
    for item in pool:
        if not _is_safe_candidate(item):
            continue
        if item.estimated_savings_usd <= Decimal("0"):
            continue
        tips.append(
            SavingsTip(
                id=item.id,
                title=item.title,
                estimated_savings_usd=item.estimated_savings_usd.quantize(
                    _USD_QUANTUM, rounding=ROUND_HALF_UP
                ),
                tradeoff=item.tradeoff,
                preserves_safety_and_verify=True,
            )
        )
    return tips


__all__ = ["SavingsCandidate", "advise_savings"]
