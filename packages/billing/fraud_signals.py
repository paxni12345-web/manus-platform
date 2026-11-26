"""Payment and credit usage fraud signal evaluator.

Callers: Checkout pre-authorization and credit top-up risk checks.
Constraints: Pure deterministic scoring; returns structured reasons for flagging.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class FraudContext:
    """Signals collected for a payment or credit usage risk evaluation."""

    owner: str
    top_ups_last_hour: int = 0
    failed_cards_last_24h: int = 0
    prior_chargebacks: int = 0
    credit_burn_rate_multiplier: Decimal = Decimal("1.0")
    card_country: str = ""
    ip_country: str = ""
    disposable_email: bool = False


@dataclass(frozen=True, slots=True)
class FraudAssessment:
    """Result of evaluating billing fraud signals."""

    owner: str
    risk_score: int
    flagged: bool
    reasons: tuple[str, ...]


def evaluate_fraud_signals(
    ctx: FraudContext,
    *,
    flag_threshold: int = 50,
) -> FraudAssessment:
    """Compute risk score and flag suspicious payment or credit patterns."""
    score = 0
    reasons: list[str] = []

    if ctx.prior_chargebacks > 0:
        score += 60
        reasons.append("prior_chargeback_history")
    if ctx.top_ups_last_hour >= 5:
        score += 35
        reasons.append("high_velocity_top_ups")
    if ctx.failed_cards_last_24h >= 3:
        score += 30
        reasons.append("multiple_failed_cards")
    if ctx.credit_burn_rate_multiplier >= Decimal("5.0"):
        score += 25
        reasons.append("anomalous_credit_burn_rate")
    if (
        ctx.card_country
        and ctx.ip_country
        and ctx.card_country.upper() != ctx.ip_country.upper()
    ):
        score += 15
        reasons.append("card_ip_country_mismatch")
    if ctx.disposable_email:
        score += 20
        reasons.append("disposable_email_domain")

    return FraudAssessment(
        owner=ctx.owner,
        risk_score=score,
        flagged=score >= flag_threshold,
        reasons=tuple(reasons),
    )


__all__ = ["FraudAssessment", "FraudContext", "evaluate_fraud_signals"]
