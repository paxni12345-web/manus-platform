"""Thai & English PII, secret, and named-entity redactor for trajectories."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Final

from packages.security.pii_redactor import PiiRedactor
from packages.security.secret_scrubber import SecretScrubber

_THAI_ID_DASHED_RE: Final[re.Pattern[str]] = re.compile(
    r"(?<!\d)\d-\d{4}-\d{5}-\d{2}-\d(?!\d)"
)
_THAI_HONORIFIC_NAME_RE: Final[re.Pattern[str]] = re.compile(
    r"(?:นาย|นางสาว|นาง|ด\.ช\.|ด\.ญ\.|คุณ)\s*[\u0E00-\u0E7F]{2,40}(?:\s+[\u0E00-\u0E7F]{2,40})?"
)
_EN_HONORIFIC_NAME_RE: Final[re.Pattern[str]] = re.compile(
    r"\b(?:Mr\.|Mrs\.|Ms\.|Dr\.)\s+[A-Z][a-z]{1,30}(?:\s+[A-Z][a-z]{1,30})?"
)
_ORG_CONFIDENTIAL_RE: Final[re.Pattern[str]] = re.compile(
    r"(?i)\b(?:ACME-INTERNAL|CONFIDENTIAL-ORG|SECRET-PROJECT-[A-Z0-9-]+)\b"
)


@dataclass(frozen=True, slots=True)
class RedactionResult:
    """Redacted text and count of distinct redaction passes that modified it."""

    text: str
    redacted: bool


class TrajectoryRedactor:
    """Redacts Thai/English PII, API secrets, cards, and named entities."""

    def __init__(
        self,
        *,
        extra_entities: tuple[str, ...] = (),
        extra_secrets: tuple[str, ...] = (),
    ) -> None:
        self._pii = PiiRedactor(enabled=True)
        self._secrets = SecretScrubber(extra_secrets=extra_secrets)
        self._extra_entities = tuple(
            sorted(
                {e.strip() for e in extra_entities if e.strip()}, key=len, reverse=True
            )
        )

    def redact_text(self, text: str) -> RedactionResult:
        """Redact PII, secrets, and named entities from a text payload."""
        if not text:
            return RedactionResult(text=text, redacted=False)
        out = self._pii.redact_text(text)
        out = self._secrets.scrub_text(out)
        out = _THAI_ID_DASHED_RE.sub("[THAI_ID_REDACTED]", out)
        out = _THAI_HONORIFIC_NAME_RE.sub("[PERSON_REDACTED]", out)
        out = _EN_HONORIFIC_NAME_RE.sub("[PERSON_REDACTED]", out)
        out = _ORG_CONFIDENTIAL_RE.sub("[ORG_REDACTED]", out)
        for entity in self._extra_entities:
            if entity in out:
                out = out.replace(entity, "[ENTITY_REDACTED]")
        return RedactionResult(text=out, redacted=(out != text))

    def redact_payload(self, payload: Any) -> Any:
        """Recursively redact strings inside dicts, lists, and tuples."""
        if isinstance(payload, str):
            return self.redact_text(payload).text
        if isinstance(payload, dict):
            return {k: self.redact_payload(v) for k, v in payload.items()}
        if isinstance(payload, list):
            return [self.redact_payload(item) for item in payload]
        if isinstance(payload, tuple):
            return tuple(self.redact_payload(item) for item in payload)
        return payload
