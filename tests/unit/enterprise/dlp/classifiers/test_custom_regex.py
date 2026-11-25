"""Unit tests for custom regex classifier and ReDoS guard."""

from __future__ import annotations

import pytest

from packages.enterprise.dlp.classifiers.custom_regex import (
    CustomRegexClassifier,
    UnsafeRegexError,
    validate_regex_safety,
)


def test_rejects_redos_nested_quantifier_patterns() -> None:
    for evil in ("(a+)+", "(a*)*", "(a|aa)+", r"(.*a)\1"):
        with pytest.raises(UnsafeRegexError):
            validate_regex_safety(evil)


def test_safe_custom_regex_rule_matches_and_tests() -> None:
    clf = CustomRegexClassifier()
    clf.add_rule("internal_ticket", r"\bPROJ-\d{4}\b", severity="medium")
    assert clf.test_pattern(r"\bPROJ-\d{4}\b", ["PROJ-1234", "OTHER-1"]) == [
        True,
        False,
    ]
    findings = clf.classify("See PROJ-9001 for details.")
    assert len(findings) == 1
    assert findings[0].category == "internal_ticket"
    assert "PROJ-9001" not in findings[0].redacted_preview
