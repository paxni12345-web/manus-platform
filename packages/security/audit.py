"""Audit logging helper decoupling security events from storage via `AuditSink`.

Sanitizes targets and metadata using `SecretScrubber` (and optional `PiiRedactor`)
before writing to any `packages.contracts.tool.AuditSink` implementation.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import JsonDict
from packages.contracts.tool import AuditSink, RiskLevel
from packages.security.pii_redactor import PiiRedactor
from packages.security.secret_scrubber import SecretScrubber

MAX_ACTOR_LEN: Final[int] = 128
MAX_ACTION_LEN: Final[int] = 128
MAX_TARGET_LEN: Final[int] = 255
MAX_IP_LEN: Final[int] = 64


class AuditEvent(BaseModel):
    """Normalized, scrubbed security audit record passed to `AuditSink`."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    actor: str = Field(max_length=MAX_ACTOR_LEN)
    action: str = Field(max_length=MAX_ACTION_LEN)
    target: str = Field(max_length=MAX_TARGET_LEN)
    meta: JsonDict = Field(default_factory=dict)
    ip: str | None = Field(default=None, max_length=MAX_IP_LEN)


class InMemoryAuditSink:
    """In-memory `AuditSink` implementation useful for unit tests and local runs."""

    def __init__(self) -> None:
        self.events: list[AuditEvent] = []

    async def record(
        self,
        actor: str,
        action: str,
        target: str,
        meta: JsonDict,
        ip: str | None,
    ) -> None:
        """Append an audit event in memory."""
        self.events.append(
            AuditEvent(
                actor=actor,
                action=action,
                target=target,
                meta=dict(meta),
                ip=ip,
            )
        )


def _truncate(value: str, limit: int) -> str:
    """Bound string field to DB column maximum length."""
    cleaned = value.strip()
    return cleaned[:limit] if len(cleaned) > limit else cleaned


def should_audit_risk(risk: RiskLevel) -> bool:
    """Return True for actions that require mandatory audit trail entries."""
    return risk in {RiskLevel.medium, RiskLevel.high}


class AuditLogger:
    """Sanitizing facade around `AuditSink` for recording security-relevant events."""

    def __init__(
        self,
        sink: AuditSink,
        *,
        scrubber: SecretScrubber | None = None,
        pii_redactor: PiiRedactor | None = None,
    ) -> None:
        self._sink = sink
        self._scrubber = scrubber or SecretScrubber()
        self._pii = pii_redactor or PiiRedactor(enabled=False)

    def sanitize_event(
        self,
        *,
        actor: str,
        action: str,
        target: str,
        meta: JsonDict | None = None,
        ip: str | None = None,
    ) -> AuditEvent:
        """Scrub secrets and optional PII and bound column lengths."""
        clean_actor = _truncate(actor or "anonymous", MAX_ACTOR_LEN)
        clean_action = _truncate(action or "unknown", MAX_ACTION_LEN)
        scrubbed_target = self._pii.redact_text(self._scrubber.scrub_text(target))
        clean_target = _truncate(scrubbed_target, MAX_TARGET_LEN)
        clean_ip = _truncate(ip, MAX_IP_LEN) if ip is not None and ip.strip() else None

        scrubbed_meta_any = self._scrubber.scrub_value(dict(meta or {}))
        scrubbed_meta_any = self._pii.redact_structure(scrubbed_meta_any)
        clean_meta: JsonDict = (
            dict(scrubbed_meta_any) if isinstance(scrubbed_meta_any, dict) else {}
        )
        return AuditEvent(
            actor=clean_actor,
            action=clean_action,
            target=clean_target,
            meta=clean_meta,
            ip=clean_ip,
        )

    async def log_event(
        self,
        *,
        actor: str,
        action: str,
        target: str,
        meta: JsonDict | None = None,
        ip: str | None = None,
    ) -> AuditEvent:
        """Sanitize and persist an audit event through the configured `AuditSink`."""
        event = self.sanitize_event(
            actor=actor,
            action=action,
            target=target,
            meta=meta,
            ip=ip,
        )
        await self._sink.record(
            event.actor,
            event.action,
            event.target,
            event.meta,
            event.ip,
        )
        return event


async def record_audit_event(
    sink: AuditSink,
    *,
    actor: str,
    action: str,
    target: str,
    meta: JsonDict | None = None,
    ip: str | None = None,
    scrubber: SecretScrubber | None = None,
    pii_redactor: PiiRedactor | None = None,
) -> AuditEvent:
    """One-shot helper to sanitize and record an event onto an `AuditSink`."""
    logger = AuditLogger(sink, scrubber=scrubber, pii_redactor=pii_redactor)
    return await logger.log_event(
        actor=actor,
        action=action,
        target=target,
        meta=meta,
        ip=ip,
    )
