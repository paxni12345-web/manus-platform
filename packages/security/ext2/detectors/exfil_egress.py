"""Outbound egress content scanner blocking secrets, credentials, and PII."""

from __future__ import annotations

import re
from typing import Final

from pydantic import BaseModel, ConfigDict

from packages.security.pii_redactor import PiiRedactor
from packages.security.secret_scrubber import SecretScrubber

_SCRUBBER: Final[SecretScrubber] = SecretScrubber()
_PII: Final[PiiRedactor] = PiiRedactor(enabled=True)
_EXTRA_SECRET_RE: Final[re.Pattern[str]] = re.compile(
    r"(?:AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|"
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)"
)


class EgressScanResult(BaseModel):
    """Result of scanning outbound content before leaving sandbox/tools."""

    model_config = ConfigDict(frozen=True)

    allowed: bool
    findings: tuple[str, ...] = ()


def scan_egress_content(text: str) -> EgressScanResult:
    """Block outbound payloads containing secrets, private keys, or PII."""
    findings: list[str] = []
    if _SCRUBBER.scrub_text(text) != text or _EXTRA_SECRET_RE.search(text):
        findings.append("secret_or_credential")
    if _PII.redact_text(text) != text:
        findings.append("pii_detected")
    return EgressScanResult(allowed=not findings, findings=tuple(findings))
