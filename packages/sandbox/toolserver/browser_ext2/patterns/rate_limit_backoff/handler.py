"""Rate limit backoff browser pattern handler.

Detects HTTP 429 / rate-limit throttling banners and emits a bounded wait
action respecting Retry-After metadata. ADR-003 compliant.
"""

from __future__ import annotations

import re

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternHandler,
    PatternResult,
)

_RETRY_RE = re.compile(r"(\d+)\s*(?:s|sec|seconds?)", re.IGNORECASE)
_RATE_TOKENS = (
    "too many requests",
    "rate limit",
    "429",
    "slow down",
    "ถูกจำกัดอัตรา",
)


class RateLimitBackoffHandler:
    """Handles rate-limited pages with bounded backoff wait actions."""

    pattern_id: str = "rate_limit_backoff"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a rate-limit notice or HTTP 429 status is present."""
        if snapshot.metadata.get("status_code") == 429:
            return True
        soup = BeautifulSoup(snapshot.html, "lxml")
        if soup.select("[data-rate-limit], [data-retry-after]"):
            return True
        lowered = f"{snapshot.title} {snapshot.text}".lower()
        return any(token in lowered for token in _RATE_TOKENS)

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Emit a bounded wait action using Retry-After or exponential backoff."""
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
        retry_el = soup.select_one("[data-retry-after]")
        retry_seconds = 5
        if retry_el is not None:
            raw_val = str(retry_el.get("data-retry-after", "5"))
            if raw_val.isdigit():
                retry_seconds = int(raw_val)
        else:
            match = _RETRY_RE.search(snapshot.text)
            if match:
                retry_seconds = int(match.group(1))
        bounded_wait = max(1, min(retry_seconds, 30))
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=(
                PatternAction(
                    kind="wait",
                    value=str(bounded_wait),
                    note="Bounded rate-limit backoff",
                ),
            ),
            extracted={"retry_after_seconds": bounded_wait},
            attempts=min(1, max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True when rate-limit banner is gone in after snapshot."""
        return self.detect(before) and not self.detect(after)


HANDLER: PatternHandler = RateLimitBackoffHandler()
