"""Secrets classifier: API keys, tokens, private keys, and connection strings."""

from __future__ import annotations

import re

from packages.enterprise.dlp.classifiers import ClassifierMatch, make_match

_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("secret_aws_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("secret_github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{36,}\b")),
    (
        "secret_api_key",
        re.compile(r"\b(?:sk-[A-Za-z0-9_-]{20,}|(?:sk|rk)_live_[A-Za-z0-9]{20,})\b"),
    ),
    ("secret_slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("secret_gcp_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    (
        "secret_private_key",
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    ),
    (
        "secret_connection_string",
        re.compile(
            r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://"
            r"[^:\s]+:[^@\s]+@[^\s]+"
        ),
    ),
    (
        "secret_jwt",
        re.compile(
            r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"
        ),
    ),
)


class SecretsClassifier:
    """Detects hardcoded credentials, API keys, private keys, and DSNs."""

    def classify(self, text: str) -> list[ClassifierMatch]:
        """Scan text for known credential and secret token patterns."""
        matches: list[ClassifierMatch] = []
        for category, pattern in _SECRET_PATTERNS:
            for m in pattern.finditer(text):
                matches.append(
                    make_match(category, text, m.start(), m.end(), severity="critical")
                )
        return matches


__all__ = ["SecretsClassifier"]
