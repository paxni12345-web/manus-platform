"""DLP enforcement actions: block, redact, warn, quarantine, allow."""

from __future__ import annotations

from dataclasses import dataclass

from packages.contracts.enterprise import DlpAction, DlpFinding


@dataclass(frozen=True, slots=True)
class DlpActionOutcome:
    """Result of applying a DLP enforcement action to content."""

    action: DlpAction
    allowed: bool
    blocked: bool
    quarantined: bool
    sanitized_text: str
    explanation: str


def redact_spans(text: str, findings: list[DlpFinding]) -> str:
    """Replace matched spans in text with non-sensitive redaction tokens."""
    if not findings:
        return text
    spans = sorted(
        ((f.start_offset, f.end_offset, f.redacted_preview) for f in findings),
        key=lambda item: (item[0], -item[1]),
    )
    merged: list[tuple[int, int, str]] = []
    for start, end, token in spans:
        if not merged or start >= merged[-1][1]:
            merged.append((start, end, token))
        elif end > merged[-1][1]:
            prev_s, _, prev_tok = merged[-1]
            merged[-1] = (prev_s, end, prev_tok)

    parts: list[str] = []
    cursor = 0
    for start, end, token in merged:
        parts.append(text[cursor:start])
        parts.append(token)
        cursor = end
    parts.append(text[cursor:])
    return "".join(parts)


def apply_dlp_action(
    text: str,
    action: DlpAction,
    findings: list[DlpFinding],
) -> DlpActionOutcome:
    """Apply the resolved DLP action and return a non-leaking explanation."""
    categories = ", ".join(sorted({f.category for f in findings})) or "none"
    summary = f"categories: {categories}, count={len(findings)}"
    if action == DlpAction.block:
        return DlpActionOutcome(
            action=action,
            allowed=False,
            blocked=True,
            quarantined=False,
            sanitized_text="",
            explanation=f"Blocked by DLP policy ({summary}).",
        )
    if action == DlpAction.quarantine:
        return DlpActionOutcome(
            action=action,
            allowed=False,
            blocked=True,
            quarantined=True,
            sanitized_text="",
            explanation=f"Quarantined by DLP policy ({summary}).",
        )
    if action == DlpAction.redact:
        return DlpActionOutcome(
            action=action,
            allowed=True,
            blocked=False,
            quarantined=False,
            sanitized_text=redact_spans(text, findings),
            explanation=f"Redacted sensitive content ({summary}).",
        )
    if action == DlpAction.warn:
        return DlpActionOutcome(
            action=action,
            allowed=True,
            blocked=False,
            quarantined=False,
            sanitized_text=text,
            explanation=f"DLP warning triggered ({summary}).",
        )
    return DlpActionOutcome(
        action=DlpAction.allow,
        allowed=True,
        blocked=False,
        quarantined=False,
        sanitized_text=text,
        explanation="No blocking DLP policy triggered.",
    )


__all__ = ["DlpActionOutcome", "apply_dlp_action", "redact_spans"]
