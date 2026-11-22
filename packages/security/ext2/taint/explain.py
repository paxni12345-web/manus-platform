"""User-friendly, secret-safe explanations for taint policy decisions."""

from __future__ import annotations

from typing import Final

from packages.contracts.security_ext2 import PolicyAction, TaintLabel, TaintSource
from packages.security.ext2.taint.labels import highest_risk_source
from packages.security.pii_redactor import PiiRedactor
from packages.security.secret_scrubber import SecretScrubber

_SCRUBBER: Final[SecretScrubber] = SecretScrubber()
_PII_REDACTOR: Final[PiiRedactor] = PiiRedactor(enabled=True)

_SOURCE_DESCRIPTIONS: Final[dict[TaintSource, str]] = {
    TaintSource.trusted_user: "trusted user input",
    TaintSource.untrusted_web: "untrusted web content",
    TaintSource.untrusted_file: "an untrusted file",
    TaintSource.untrusted_tool: "an external tool output",
    TaintSource.memory: "stored memory",
    TaintSource.secret: "sensitive secret data",
}


def _safe_hint(text: str) -> str:
    if not text:
        return ""
    scrubbed = _SCRUBBER.scrub_text(text)
    redacted = _PII_REDACTOR.redact_text(scrubbed)
    return redacted[:160]


def explain_taint_decision(
    tool_name: str,
    action: PolicyAction,
    label: TaintLabel,
    *,
    origin_hint: str = "",
) -> str:
    """Build a clear, non-leaky explanation of why a taint decision was made."""
    top_source = highest_risk_source(label)
    source_desc = _SOURCE_DESCRIPTIONS.get(top_source, "external data")
    safe_origin = _safe_hint(origin_hint or label.origin_ref)
    origin_clause = f" (source: {safe_origin})" if safe_origin else ""

    if action == PolicyAction.deny:
        return (
            f"Blocked '{tool_name}': arguments contain {source_desc}{origin_clause} "
            "which is not permitted to flow into this sink."
        )
    if action == PolicyAction.ask:
        return (
            f"Approval required for '{tool_name}': arguments are derived from "
            f"{source_desc}{origin_clause}. "
            "Please review and confirm before proceeding."
        )
    if label.declassified:
        return (
            f"Allowed '{tool_name}': tainted arguments were explicitly "
            "approved by user."
        )
    return f"Allowed '{tool_name}': arguments originate from {source_desc}."
