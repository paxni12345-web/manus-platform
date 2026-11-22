"""Unit tests for browser_ext2.action_verifier."""

from __future__ import annotations

from packages.sandbox.toolserver.browser_ext2.action_verifier import (
    ActionExpectation,
    verify_action,
)


def test_catches_noop_click() -> None:
    html = "<div><button>Save</button><span>Status: Idle</span></div>"
    res = verify_action(
        html,
        html,
        before_url="https://app.local/edit",
        after_url="https://app.local/edit",
    )
    assert res.succeeded is False
    assert res.reason == "no_observable_change"


def test_verifies_expected_dom_and_url_change() -> None:
    before = "<div><button>Save</button><span>Status: Idle</span></div>"
    after = "<div><button>Save</button><span>Status: Saved</span></div>"
    res = verify_action(
        before,
        after,
        before_url="https://app.local/edit",
        after_url="https://app.local/done",
        expectation=ActionExpectation(
            expected_url_contains="/done",
            expected_text_added="Status: Saved",
        ),
    )
    assert res.succeeded is True
    assert res.url_changed is True
    assert res.dom_changed is True
