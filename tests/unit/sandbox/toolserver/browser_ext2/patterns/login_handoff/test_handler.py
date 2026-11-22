"""Unit tests for login_handoff pattern handler."""

from __future__ import annotations

from pathlib import Path

import yaml

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PatternHandler,
    snapshot_from_html,
)
from packages.sandbox.toolserver.browser_ext2.patterns.login_handoff.handler import (
    HANDLER,
    LoginHandoffHandler,
)

_DIR = (
    Path(__file__).resolve().parents[7]
    / "packages/sandbox/toolserver/browser_ext2/patterns/login_handoff"
)


def _load_fixture() -> str:
    return (_DIR / "fixture.html").read_text(encoding="utf-8")


def _load_scenarios() -> dict[str, object]:
    data = yaml.safe_load((_DIR / "scenarios.yaml").read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def test_protocol_conformance() -> None:
    assert isinstance(HANDLER, PatternHandler)
    assert isinstance(LoginHandoffHandler(), PatternHandler)
    assert HANDLER.pattern_id == "login_handoff"


def test_strict_handoff_and_no_credential_actions() -> None:
    snap = snapshot_from_html(_load_fixture())
    assert HANDLER.detect(snap) is True
    result = HANDLER.handle(snap, max_attempts=3)
    assert result.detected is True
    assert result.succeeded is False
    assert result.requires_handoff is True
    assert "authentication required" in result.handoff_reason.lower()
    assert result.actions == ()
    assert result.extracted["auth_kind"] == "password_login"


def test_mfa_prompt_handoff() -> None:
    mfa = snapshot_from_html(
        "<form><label>2FA Code</label>"
        "<input name='otp' autocomplete='one-time-code' /></form>"
    )
    res = HANDLER.handle(mfa)
    assert res.detected is True
    assert res.requires_handoff is True
    assert res.actions == ()
    assert res.extracted["auth_kind"] == "mfa_prompt"


def test_verify_and_negative() -> None:
    before = snapshot_from_html(_load_fixture())
    scenarios = _load_scenarios()
    scenario_list = scenarios["scenarios"]
    assert isinstance(scenario_list, list)
    after = snapshot_from_html(str(scenario_list[1]["after_html"]))
    assert HANDLER.verify(before, after) is True
    assert HANDLER.verify(before, before) is False

    plain = snapshot_from_html("<html><body><p>Public docs</p></body></html>")
    assert HANDLER.detect(plain) is False
    res_plain = HANDLER.handle(plain)
    assert res_plain.requires_handoff is False
    assert res_plain.actions == ()
