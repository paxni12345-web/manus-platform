"""Print-to-PDF browser pattern handler.

Detects printable document views or PDF export triggers and emits a controlled
print_to_pdf action. ADR-003 compliant.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternHandler,
    PatternResult,
)


class PrintToPdfHandler:
    """Detects printable views or PDF export buttons and emits print_to_pdf."""

    pattern_id: str = "print_to_pdf"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a print/PDF export trigger or print-ready view exists."""
        soup = BeautifulSoup(snapshot.html, "lxml")
        if soup.select("[data-print-pdf], [data-printable='true']"):
            return True
        lowered = snapshot.text.lower()
        return "print to pdf" in lowered or "พิมพ์เป็น pdf" in lowered

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Emit print_to_pdf action with suggested filename."""
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        if not self.detect(snapshot):
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
                attempts=1,
            )
        soup = BeautifulSoup(snapshot.html, "lxml")
        trigger = soup.select_one("[data-print-pdf]")
        selector = (
            f"#{trigger['id']}"
            if trigger is not None and trigger.get("id")
            else "[data-print-pdf]"
        )
        filename = (
            str(trigger.get("data-filename", "document.pdf"))
            if trigger is not None
            else "document.pdf"
        )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=(
                PatternAction(
                    kind="print_to_pdf",
                    selector=selector,
                    value=filename,
                    note="Render printable view to PDF",
                ),
            ),
            extracted={"filename": filename},
            attempts=min(1, max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True if print job was triggered or PDF artifact recorded."""
        if not self.detect(before):
            return False
        if after.metadata.get("pdf_exported") is True:
            return True
        a_soup = BeautifulSoup(after.html, "lxml")
        return bool(a_soup.select('[data-pdf-generated="true"]'))


HANDLER: PatternHandler = PrintToPdfHandler()
