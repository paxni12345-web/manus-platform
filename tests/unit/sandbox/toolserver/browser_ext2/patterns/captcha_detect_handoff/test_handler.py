"""Unit tests for captcha_detect_handoff pattern handler."""

from __future__ import annotations

from pathlib import Path

import yaml

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PatternHandler,
    snapshot_from_html,
)
from packages.sandbox.toolserver.browser_ext2.patterns.captcha_detect_handoff import (
    handler as _mod,
)

HANDLER = _mod.HANDLER
CaptchaDetectHandoffHandler = _mod.CaptchaDetectHandoffHandler

_DIR = (
    Path(__file__).resolve().parents[7]
    / "packages/sandbox/toolserver/browser_ext2/patterns/captcha_detect_handoff"
)


def _load_fixture() -> str:
    return (_DIR / "fixture.html").read_text(encoding="utf-8")


def _load_scenarios() -> dict[str, object]:
    data = yaml.safe_load((_DIR / "scenarios.yaml").read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def test_protocol_conformance() -> None:
    assert isinstance(HANDLER, PatternHandler)
    assert isinstance(CaptchaDetectHandoffHandler(), PatternHandler)
    assert HANDLER.pattern_id == "captcha_detect_handoff"


def test_strict_handoff_and_no_bypass_actions() -> None:
    snap = snapshot_from_html(_load_fixture())
    assert HANDLER.detect(snap) is True
    result = HANDLER.handle(snap, max_attempts=3)
    assert result.detected is True
    assert result.succeeded is False
    assert result.requires_handoff is True
    assert "human verification" in result.handoff_reason.lower()
    assert result.actions == ()
    assert result.extracted["provider"] == "cloudflare_turnstile"


def test_recaptcha_and_hcaptcha_variants() -> None:
    recap = snapshot_from_html("<div class='g-recaptcha' data-sitekey='abc'></div>")
    res_recap = HANDLER.handle(recap)
    assert res_recap.requires_handoff is True
    assert res_recap.actions == ()
    assert res_recap.extracted["provider"] == "recaptcha"

    hcap = snapshot_from_html("<div class='h-captcha' data-sitekey='xyz'></div>")
    res_hcap = HANDLER.handle(hcap)
    assert res_hcap.requires_handoff is True
    assert res_hcap.actions == ()
    assert res_hcap.extracted["provider"] == "hcaptcha"


def test_verify_and_negative() -> None:
    before = snapshot_from_html(_load_fixture())
    scenarios = _load_scenarios()
    scenario_list = scenarios["scenarios"]
    assert isinstance(scenario_list, list)
    after = snapshot_from_html(str(scenario_list[1]["after_html"]))
    assert HANDLER.verify(before, after) is True
    assert HANDLER.verify(before, before) is False

    plain = snapshot_from_html("<html><body><p>Normal page</p></body></html>")
    assert HANDLER.detect(plain) is False
    res_plain = HANDLER.handle(plain)
    assert res_plain.requires_handoff is False
    assert res_plain.actions == ()
