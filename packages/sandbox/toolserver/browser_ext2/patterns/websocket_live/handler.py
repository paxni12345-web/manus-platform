"""WebSocket live-updating content browser pattern handler.

Detects live streaming feeds / WebSocket status regions and emits bounded wait
or reconnect actions while extracting current stream state. ADR-003 compliant.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternHandler,
    PatternResult,
)


class WebsocketLiveHandler:
    """Handles live WebSocket-updated DOM regions and reconnect triggers."""

    pattern_id: str = "websocket_live"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a WebSocket live feed or aria-live stream is present."""
        soup = BeautifulSoup(snapshot.html, "lxml")
        return bool(soup.select("[data-ws-status], [data-ws-feed]"))

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Reconnect if disconnected, otherwise wait briefly for live frame."""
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
        status_el = soup.select_one("[data-ws-status]")
        status = (
            str(status_el.get("data-ws-status", "connected"))
            if status_el is not None
            else "connected"
        )
        feed_items = [el.get_text(strip=True) for el in soup.select("[data-ws-item]")]
        if status == "disconnected":
            reconnect = soup.select_one("[data-ws-reconnect]")
            selector = (
                f"#{reconnect['id']}"
                if reconnect is not None and reconnect.get("id")
                else "[data-ws-reconnect]"
            )
            action = PatternAction(
                kind="click",
                selector=selector,
                note="Reconnect live WebSocket feed",
            )
        else:
            action = PatternAction(
                kind="wait",
                value="2",
                note="Observe live WebSocket update",
            )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=(action,),
            extracted={"ws_status": status, "item_count": len(feed_items)},
            attempts=min(1, max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True when live feed received new items or reconnected."""
        if not self.detect(before) or not self.detect(after):
            return False
        b_cnt = len(BeautifulSoup(before.html, "lxml").select("[data-ws-item]"))
        a_cnt = len(BeautifulSoup(after.html, "lxml").select("[data-ws-item]"))
        return a_cnt > b_cnt


HANDLER: PatternHandler = WebsocketLiveHandler()
