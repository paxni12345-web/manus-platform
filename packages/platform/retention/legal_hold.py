"""Legal hold registry blocking deletion of held users, orgs, or tasks.

Callers: RetentionPurgeJob and PdpaService.
Constraints: Any active hold on owner_id or resource_id blocks deletion.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from packages.contracts.common import utc_now


class LegalHoldError(PermissionError):
    """Raised when deletion is attempted on a resource under legal hold."""


@dataclass(frozen=True, slots=True)
class LegalHoldEntry:
    """Active legal hold binding an owner/resource with a case reference."""

    subject_id: str
    reason: str
    placed_at: datetime


class LegalHoldRegistry:
    """In-memory / DB-backed registry of active legal holds."""

    def __init__(self) -> None:
        self._holds: dict[str, LegalHoldEntry] = {}

    def place_hold(self, subject_id: str, *, reason: str) -> LegalHoldEntry:
        """Place a legal hold on subject_id."""
        entry = LegalHoldEntry(
            subject_id=subject_id, reason=reason, placed_at=utc_now()
        )
        self._holds[subject_id] = entry
        return entry

    def release_hold(self, subject_id: str) -> bool:
        """Remove a legal hold from subject_id."""
        return self._holds.pop(subject_id, None) is not None

    def is_held(self, subject_id: str) -> bool:
        """Return True when subject_id is under an active legal hold."""
        return subject_id in self._holds

    def assert_not_held(self, subject_id: str) -> None:
        """Raise LegalHoldError if subject_id is under legal hold."""
        if self.is_held(subject_id):
            raise LegalHoldError(
                f"Deletion blocked: {subject_id!r} is under active legal hold"
            )


__all__ = ["LegalHoldEntry", "LegalHoldError", "LegalHoldRegistry"]
