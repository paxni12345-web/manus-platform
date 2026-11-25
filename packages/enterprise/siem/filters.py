"""SIEM field filtering and PII/user-content redaction."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.enterprise import SiemConfig
from packages.enterprise.siem.formats import SiemEvent

_DEFAULT_USER_CONTENT_KEYS: frozenset[str] = frozenset(
    {
        "prompt",
        "user_prompt",
        "content",
        "output",
        "response",
        "completion",
        "message",
        "body",
        "raw_text",
    }
)

_DEFAULT_SECRET_KEYS: frozenset[str] = frozenset(
    {"secret", "password", "token", "api_key", "authorization", "credential"}
)

_DEFAULT_PII_KEYS: frozenset[str] = frozenset(
    {"email", "phone", "ssn", "ip_address", "address"}
)


class SiemFilterConfig(BaseModel):
    """Configuration controlling which fields are redacted before SIEM export."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    include_user_content: bool = False
    mask_pii: bool = True
    redact_fields: list[str] = Field(default_factory=list)
    redacted_placeholder: str = "[REDACTED]"


class SiemEventFilter:
    """Strips user content, secrets, and PII from SiemEvents by default."""

    def __init__(self, config: SiemFilterConfig | None = None) -> None:
        self._config = config or SiemFilterConfig()

    @classmethod
    def from_siem_config(cls, siem_config: SiemConfig) -> SiemEventFilter:
        """Build a filter incorporating SiemConfig.redact_fields."""
        return cls(SiemFilterConfig(redact_fields=list(siem_config.redact_fields)))

    def filter_event(self, event: SiemEvent) -> SiemEvent:
        """Return a sanitized copy of event with sensitive attributes redacted."""
        blocked = set(_DEFAULT_SECRET_KEYS) | {
            k.lower() for k in self._config.redact_fields
        }
        if not self._config.include_user_content:
            blocked |= _DEFAULT_USER_CONTENT_KEYS
        if self._config.mask_pii:
            blocked |= _DEFAULT_PII_KEYS

        sanitized: dict[str, str | int | float | bool] = {}
        for key, val in event.attributes.items():
            if key.lower() in blocked:
                if not self._config.include_user_content and (
                    key.lower() in _DEFAULT_USER_CONTENT_KEYS
                ):
                    continue
                sanitized[key] = self._config.redacted_placeholder
            else:
                sanitized[key] = val

        return event.model_copy(update={"attributes": sanitized})

    def filter_batch(self, events: list[SiemEvent]) -> list[SiemEvent]:
        """Sanitize a batch of SiemEvents."""
        return [self.filter_event(e) for e in events]
