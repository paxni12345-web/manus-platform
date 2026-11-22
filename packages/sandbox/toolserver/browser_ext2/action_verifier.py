"""Action outcome verification comparing before/after URL, DOM, and text.

Callers: browser_ext2 retry_strategies, trace_capture.
Constraints: ADR-003 compliant; no Playwright dependency.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from bs4 import BeautifulSoup

_WS_RE = re.compile(r"\s+")


@dataclass(frozen=True, slots=True)
class ActionExpectation:
    """Expected state change after executing a browser action."""

    expected_url_contains: str = ""
    expected_text_added: str = ""
    expected_text_removed: str = ""
    require_any_change: bool = True


@dataclass(frozen=True, slots=True)
class VerificationResult:
    """Outcome of verifying whether a browser action took effect."""

    succeeded: bool
    url_changed: bool
    dom_changed: bool
    added_lines: tuple[str, ...]
    removed_lines: tuple[str, ...]
    reason: str


def _normalized_lines(html: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    raw = soup.get_text("\n", strip=True)
    return [_WS_RE.sub(" ", line).strip() for line in raw.splitlines() if line.strip()]


def verify_action(
    before_html: str,
    after_html: str,
    *,
    before_url: str = "",
    after_url: str = "",
    expectation: ActionExpectation | None = None,
) -> VerificationResult:
    """Verify whether an action produced the expected URL/DOM/text transition."""
    exp = expectation or ActionExpectation()
    url_changed = before_url != after_url
    dom_changed = before_html.strip() != after_html.strip()

    before_lines = _normalized_lines(before_html)
    after_lines = _normalized_lines(after_html)
    before_set = set(before_lines)
    after_set = set(after_lines)
    added = tuple(line for line in after_lines if line not in before_set)
    removed = tuple(line for line in before_lines if line not in after_set)

    if exp.expected_url_contains and exp.expected_url_contains not in after_url:
        return VerificationResult(
            succeeded=False,
            url_changed=url_changed,
            dom_changed=dom_changed,
            added_lines=added,
            removed_lines=removed,
            reason=f"url_missing:{exp.expected_url_contains}",
        )

    after_joined = " ".join(after_lines)
    if exp.expected_text_added and exp.expected_text_added not in after_joined:
        return VerificationResult(
            succeeded=False,
            url_changed=url_changed,
            dom_changed=dom_changed,
            added_lines=added,
            removed_lines=removed,
            reason=f"expected_text_not_added:{exp.expected_text_added}",
        )

    if exp.expected_text_removed and exp.expected_text_removed in after_joined:
        return VerificationResult(
            succeeded=False,
            url_changed=url_changed,
            dom_changed=dom_changed,
            added_lines=added,
            removed_lines=removed,
            reason=f"expected_text_still_present:{exp.expected_text_removed}",
        )

    if exp.require_any_change and not (url_changed or dom_changed):
        return VerificationResult(
            succeeded=False,
            url_changed=False,
            dom_changed=False,
            added_lines=(),
            removed_lines=(),
            reason="no_observable_change",
        )

    return VerificationResult(
        succeeded=True,
        url_changed=url_changed,
        dom_changed=dom_changed,
        added_lines=added,
        removed_lines=removed,
        reason="verified",
    )
