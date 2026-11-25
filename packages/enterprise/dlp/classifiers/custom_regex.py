"""Org-defined custom regex classifier with structural and timing ReDoS guards."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass

from packages.enterprise.dlp.classifiers import ClassifierMatch, make_match

_MAX_PATTERN_LEN = 500
_MAX_EVAL_MS = 10.0
_NESTED_QUANTIFIER_RE = re.compile(r"\((?:[^()\\]|\\.)*[+*](?:[^()\\]|\\.)*\)[+*{]")
_OVERLAPPING_ALT_QUANT_RE = re.compile(r"\((?:[^()\\|]|\\.)*\|(?:[^()\\]|\\.)*\)[+*{]")
_BACKREF_RE = re.compile(r"\\[1-9]")


class UnsafeRegexError(ValueError):
    """Raised when a custom regex pattern fails ReDoS safety validation."""


def validate_regex_safety(pattern: str) -> re.Pattern[str]:
    """Validate and compile a custom regex, rejecting ReDoS-prone constructs."""
    if not pattern or len(pattern) > _MAX_PATTERN_LEN:
        raise UnsafeRegexError("Pattern is empty or exceeds max length")
    if _NESTED_QUANTIFIER_RE.search(pattern):
        raise UnsafeRegexError("Nested quantifiers are disallowed (ReDoS risk)")
    if _OVERLAPPING_ALT_QUANT_RE.search(pattern):
        raise UnsafeRegexError("Quantified alternation is disallowed (ReDoS risk)")
    if _BACKREF_RE.search(pattern):
        raise UnsafeRegexError("Backreferences are disallowed (ReDoS risk)")
    try:
        compiled = re.compile(pattern)
    except re.error as exc:
        raise UnsafeRegexError(f"Invalid regex syntax: {exc}") from exc

    # Probe with pathological inputs to catch remaining exponential patterns.
    probes = ("a" * 32 + "!", "0" * 32 + "X", " " * 32 + "!")
    for probe in probes:
        start = time.perf_counter()
        compiled.search(probe)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        if elapsed_ms > _MAX_EVAL_MS:
            raise UnsafeRegexError(
                f"Pattern evaluation exceeded {_MAX_EVAL_MS}ms safety budget"
            )
    return compiled


@dataclass(frozen=True, slots=True)
class CustomRegexRule:
    """Validated custom regex rule definition."""

    category: str
    compiled: re.Pattern[str]
    severity: str = "high"


class CustomRegexClassifier:
    """Executes org-defined regex rules validated against ReDoS."""

    def __init__(self) -> None:
        self._rules: list[CustomRegexRule] = []

    def add_rule(self, category: str, pattern: str, severity: str = "high") -> None:
        """Validate and register a custom regex rule."""
        compiled = validate_regex_safety(pattern)
        self._rules.append(
            CustomRegexRule(category=category, compiled=compiled, severity=severity)
        )

    def test_pattern(self, pattern: str, samples: list[str]) -> list[bool]:
        """Validate a pattern and return whether each sample matches."""
        compiled = validate_regex_safety(pattern)
        return [bool(compiled.search(sample)) for sample in samples]

    def classify(self, text: str) -> list[ClassifierMatch]:
        """Scan text against all registered custom regex rules."""
        matches: list[ClassifierMatch] = []
        for rule in self._rules:
            sev = (
                rule.severity
                if rule.severity in {"low", "medium", "high", "critical"}
                else "high"
            )
            for m in rule.compiled.finditer(text):
                matches.append(
                    make_match(
                        rule.category,
                        text,
                        m.start(),
                        m.end(),
                        severity=sev,  # type: ignore[arg-type]
                    )
                )
        return matches


__all__ = [
    "CustomRegexClassifier",
    "CustomRegexRule",
    "UnsafeRegexError",
    "validate_regex_safety",
]
