"""Unit tests for payment and credit fraud signal scoring."""

from __future__ import annotations

from decimal import Decimal

from packages.billing.fraud_signals import FraudContext, evaluate_fraud_signals


def test_suspicious_case_is_flagged_with_reasons() -> None:
    ctx = FraudContext(
        owner="u-risky",
        top_ups_last_hour=6,
        failed_cards_last_24h=4,
        prior_chargebacks=1,
        credit_burn_rate_multiplier=Decimal("8.0"),
        card_country="US",
        ip_country="TH",
        disposable_email=True,
    )
    res = evaluate_fraud_signals(ctx)
    assert res.flagged is True
    assert res.risk_score >= 50
    assert "prior_chargeback_history" in res.reasons
    assert "high_velocity_top_ups" in res.reasons


def test_normal_case_not_flagged() -> None:
    ctx = FraudContext(owner="u-clean", card_country="TH", ip_country="TH")
    res = evaluate_fraud_signals(ctx)
    assert res.flagged is False
    assert res.reasons == ()
