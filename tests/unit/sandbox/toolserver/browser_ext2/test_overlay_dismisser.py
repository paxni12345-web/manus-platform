"""Unit tests for browser_ext2.overlay_dismisser."""

from __future__ import annotations

from packages.sandbox.toolserver.browser_ext2.overlay_dismisser import (
    dismiss_safe_overlays,
)


def test_dismisses_cookie_hell_without_accepting_all() -> None:
    cookie_hell_html = """
    <div id="cookie-consent-banner" class="gdpr-modal">
      <p>We use 400 tracking partners.</p>
      <button id="accept-all">Accept All</button>
      <button id="reject-all">Reject All</button>
    </div>
    <div class="newsletter-popup">
      <button id="sub-btn">Subscribe</button>
      <button id="close-nl">No Thanks</button>
    </div>
    """
    res = dismiss_safe_overlays(cookie_hell_html)
    assert res.detected is True
    assert res.dismissed is True
    assert res.requires_handoff is False
    assert res.chosen_action is not None
    assert res.chosen_action.selector == "#reject-all"
    assert all("Accept" not in res.chosen_action.label for _ in [1])
    assert any(c.label == "Accept All" for c in res.skipped_unsafe)


def test_requires_handoff_when_only_binding_accept_exists() -> None:
    html = """
    <div id="tos-modal" class="modal">
      <button id="agree-buy">Agree &amp; Buy</button>
    </div>
    """
    res = dismiss_safe_overlays(html)
    assert res.detected is True
    assert res.dismissed is False
    assert res.requires_handoff is True
    assert res.chosen_action is None
