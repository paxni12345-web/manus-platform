"""Explicit, audited taint declassification requiring user confirmation."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import UtcDateTime, utc_now
from packages.contracts.security_ext2 import TaintLabel, TaintSource
from packages.security.ext2.taint.labels import has_secret


class DeclassificationError(ValueError):
    """Raised when silent or unauthorized declassification is attempted."""


class DeclassificationRequest(BaseModel):
    """Explicit user request to declassify specific content for a target sink."""

    model_config = ConfigDict(frozen=True)

    content_digest: str = Field(min_length=1, max_length=128)
    label: TaintLabel
    target_sink: str = Field(min_length=1, max_length=128)
    user_id: str = Field(min_length=1, max_length=128)
    confirmed: bool
    reason: str = Field(min_length=1, max_length=512)


class DeclassificationRecord(BaseModel):
    """Immutable audit record emitted on every successful declassification."""

    model_config = ConfigDict(frozen=True)

    user_id: str
    target_sink: str
    content_digest: str
    sources: tuple[TaintSource, ...]
    reason: str
    recorded_at: UtcDateTime = Field(default_factory=utc_now)


def declassify_label(
    request: DeclassificationRequest,
    audit_log: list[DeclassificationRecord] | None = None,
) -> tuple[TaintLabel, DeclassificationRecord]:
    """Declassify a label only with explicit user confirmation and audit logging."""
    if not request.confirmed:
        raise DeclassificationError(
            "Silent declassification is forbidden: "
            "explicit user confirmation is required."
        )
    if not request.user_id.strip():
        raise DeclassificationError("Declassification requires a non-empty user_id.")
    if not request.reason.strip():
        raise DeclassificationError("Declassification requires a non-empty reason.")
    if not request.content_digest.strip():
        raise DeclassificationError(
            "Declassification requires a specific content_digest."
        )
    if has_secret(request.label):
        raise DeclassificationError("Secret-tainted data cannot be declassified.")

    new_label = TaintLabel(
        sources=request.label.sources,
        declassified=True,
        approved_by=request.user_id.strip(),
        origin_ref=request.label.origin_ref,
    )
    record = DeclassificationRecord(
        user_id=request.user_id.strip(),
        target_sink=request.target_sink.strip(),
        content_digest=request.content_digest.strip(),
        sources=tuple(sorted(request.label.sources, key=lambda s: s.value)),
        reason=request.reason.strip(),
    )
    if audit_log is not None:
        audit_log.append(record)
    return new_label, record
