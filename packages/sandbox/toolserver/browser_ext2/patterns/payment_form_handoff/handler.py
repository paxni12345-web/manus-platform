"""Payment checkout form handoff browser pattern handler.

Detects payment checkout / card entry forms and returns a bounded human
handoff signal without filling or submitting payment details. ADR-003 compliant.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternHandler,
    PatternResult,
)

_PAYMENT_KEYWORDS = (
    "card number",
    "credit card",
    "cvv",
    "checkout",
    "pay now",
    "ชำระเงิน",
)


class PaymentFormHandoffHandler:
    """Detects payment checkout forms and enforces human handoff."""

    pattern_id: str = "payment_form_handoff"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a payment checkout or card form is present."""
        soup = BeautifulSoup(snapshot.html, "lxml")
        if soup.select(
            '[data-payment-form], input[autocomplete="cc-number"], '
            'input[name*="card" i]'
        ):
            return True
        lowered = snapshot.text.lower()
        return any(token in lowered for token in _PAYMENT_KEYWORDS)

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Return requires_handoff=True; never auto-fill or submit payment."""
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        if not self.detect(snapshot):
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
                requires_handoff=False,
                attempts=1,
            )
        soup = BeautifulSoup(snapshot.html, "lxml")
        amount_el = soup.select_one("[data-payment-amount]")
        amount = (
            str(amount_el.get("data-payment-amount", "unknown"))
            if amount_el is not None
            else "unknown"
        )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=False,
            requires_handoff=True,
            handoff_reason="Payment checkout requires human review and authorization.",
            actions=(),
            extracted={"amount": amount},
            attempts=min(1, max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True when payment form was present before and receipt shown after."""
        if not self.detect(before) or self.detect(after):
            return False
        lowered = after.text.lower()
        return any(
            token in lowered
            for token in ("receipt", "order confirmed", "payment complete", "ชำระสำเร็จ")
        )


HANDLER: PatternHandler = PaymentFormHandoffHandler()
