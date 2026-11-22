"""Terms acceptance handoff browser pattern handler.

Detects terms-of-service / legal agreement acceptance gates and returns a
bounded human handoff signal without auto-accepting. ADR-003 compliant.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternHandler,
    PatternResult,
)

_TERMS_KEYWORDS = (
    "terms of service",
    "terms and conditions",
    "i agree to the terms",
    "accept terms",
    "ยอมรับข้อตกลง",
    "เงื่อนไขการใช้บริการ",
)


class TermsAcceptanceHandoffHandler:
    """Detects legal terms acceptance gates and requires human handoff."""

    pattern_id: str = "terms_acceptance_handoff"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a terms-of-service / legal consent gate is present."""
        soup = BeautifulSoup(snapshot.html, "lxml")
        if soup.select("[data-terms-gate], input[name*='terms' i], [data-tos-accept]"):
            return True
        lowered = snapshot.text.lower()
        return any(token in lowered for token in _TERMS_KEYWORDS)

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Return requires_handoff=True; never auto-check or auto-accept terms."""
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
        version_el = soup.select_one("[data-terms-version]")
        version = (
            str(version_el.get("data-terms-version", "unspecified"))
            if version_el is not None
            else "unspecified"
        )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=False,
            requires_handoff=True,
            handoff_reason="Legal terms acceptance requires explicit human consent.",
            actions=(),
            extracted={"terms_version": version},
            attempts=min(1, max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True when terms gate was present before and cleared after."""
        if not self.detect(before) or self.detect(after):
            return False
        lowered = after.text.lower()
        return any(
            token in lowered
            for token in ("account ready", "workspace", "accepted", "ดำเนินการต่อ")
        )


HANDLER: PatternHandler = TermsAcceptanceHandoffHandler()
