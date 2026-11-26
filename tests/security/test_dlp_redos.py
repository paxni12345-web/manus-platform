"""Security test: org-defined custom DLP regexes reject ReDoS patterns."""

from __future__ import annotations

import pytest

from packages.enterprise.dlp.classifiers.custom_regex import (
    CustomRegexClassifier,
    UnsafeRegexError,
    validate_regex_safety,
)


@pytest.mark.security
@pytest.mark.parametrize(
    "evil_pattern",
    [
        r"(a+)+$",
        r"(a*)*b",
        r"([a-zA-Z]+)*",
        r"(a|a)+b",
        r"(foo|foobar)+",
        r"(a+)\1+",
        "a" * 501,
        "",
    ],
)
def test_custom_regex_rejects_redos_patterns(evil_pattern: str) -> None:
    """Nested quantifiers, quantified alternations, backrefs, and huge patterns fail."""
    with pytest.raises(UnsafeRegexError):
        validate_regex_safety(evil_pattern)

    clf = CustomRegexClassifier()
    with pytest.raises(UnsafeRegexError):
        clf.add_rule("custom_secret", evil_pattern)


@pytest.mark.security
def test_custom_regex_allows_safe_bounded_pattern() -> None:
    """Safe linear-time org regex compiles and matches expected tokens."""
    clf = CustomRegexClassifier()
    clf.add_rule("internal_id", r"EMP-[0-9]{6}")
    matches = clf.classify("Employee EMP-123456 accessed the report.")
    assert len(matches) == 1
    assert matches[0].category == "internal_id"
