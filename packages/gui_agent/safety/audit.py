"""Audit logger for GUI actions with mandatory screenshot masking enforcement."""

from __future__ import annotations

from datetime import datetime, timedelta

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import UtcDateTime, new_ulid, utc_now
from packages.contracts.gui import GuiActionSpec, GuiStepRecord


class GuiAuditEntry(BaseModel):
    """Immutable audit record for a single GUI action."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    entry_id: str = Field(default_factory=new_ulid)
    session_id: str
    step_index: int = Field(ge=0)
    action: GuiActionSpec
    ok: bool
    masked_screenshot_key: str | None = None
    masked: bool = True
    redacted_ocr: str = ""
    created_at: UtcDateTime = Field(default_factory=utc_now)


class GuiAuditLogger:
    """Stores GUI action audit logs and rejects unmasked screenshot references."""

    def __init__(self, retention_days: int = 7) -> None:
        self._retention_days = retention_days
        self._entries: dict[str, list[GuiAuditEntry]] = {}

    def log_step(
        self,
        session_id: str,
        step_index: int,
        action: GuiActionSpec,
        *,
        ok: bool,
        masked_screenshot_key: str | None = None,
        masked: bool = True,
        redacted_ocr: str = "",
        created_at: datetime | None = None,
    ) -> GuiAuditEntry:
        """Record an action step; reject any unmasked screenshot reference."""
        if masked_screenshot_key is not None and not masked:
            raise ValueError(
                "Refusing to audit unmasked screenshot; mask sensitive regions first"
            )
        entry = GuiAuditEntry(
            session_id=session_id,
            step_index=step_index,
            action=action,
            ok=ok,
            masked_screenshot_key=masked_screenshot_key,
            masked=masked,
            redacted_ocr=redacted_ocr,
            created_at=created_at or utc_now(),
        )
        self._entries.setdefault(session_id, []).append(entry)
        return entry

    def get_entries(self, session_id: str) -> tuple[GuiAuditEntry, ...]:
        """Return all audit entries for a session in chronological order."""
        return tuple(self._entries.get(session_id, ()))

    def to_step_records(self, session_id: str) -> tuple[GuiStepRecord, ...]:
        """Convert audit entries to contract-level GuiStepRecord objects."""
        return tuple(
            GuiStepRecord(
                id=entry.entry_id,
                session_id=entry.session_id,
                step_index=entry.step_index,
                action=entry.action,
                ok=entry.ok,
                masked_screenshot_key=entry.masked_screenshot_key,
                created_at=entry.created_at,
            )
            for entry in self._entries.get(session_id, ())
        )

    def prune_expired(self, *, now: datetime | None = None) -> int:
        """Delete audit entries older than retention_days and return pruned count."""
        current = now or utc_now()
        cutoff = current - timedelta(days=self._retention_days)
        pruned = 0
        for session_id, entries in list(self._entries.items()):
            kept = [e for e in entries if e.created_at >= cutoff]
            pruned += len(entries) - len(kept)
            self._entries[session_id] = kept
        return pruned
