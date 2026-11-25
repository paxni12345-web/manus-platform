"""Legal hold creation, release, and real-time scope matching."""

from __future__ import annotations

from datetime import UTC, datetime

from packages.contracts.enterprise import CustodianAck, LegalHold


class LegalHoldRegistry:
    """In-memory registry for creating, releasing, and matching legal holds."""

    def __init__(self) -> None:
        self._holds: dict[str, LegalHold] = {}

    def create_hold(
        self,
        *,
        hold_id: str,
        org_id: str,
        reason: str,
        created_by: str,
        user_ids: list[str] | None = None,
        keywords: list[str] | None = None,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
    ) -> LegalHold:
        """Create and immediately activate a legal hold."""
        if hold_id in self._holds:
            raise ValueError(f"Legal hold '{hold_id}' already exists")
        hold = LegalHold(
            hold_id=hold_id,
            org_id=org_id,
            reason=reason,
            created_by=created_by,
            user_ids=list(user_ids or []),
            keywords=list(keywords or []),
            start_at=start_at,
            end_at=end_at,
            active=True,
        )
        self._holds[hold_id] = hold
        return hold

    def release_hold(
        self, hold_id: str, *, released_at: datetime | None = None
    ) -> LegalHold:
        """Release an active legal hold."""
        hold = self._holds.get(hold_id)
        if hold is None:
            raise KeyError(f"Unknown legal hold '{hold_id}'")
        updated = hold.model_copy(
            update={
                "active": False,
                "released_at": released_at or datetime.now(tz=UTC),
            }
        )
        self._holds[hold_id] = updated
        return updated

    def get_hold(self, hold_id: str) -> LegalHold | None:
        """Return a hold by ID if present."""
        return self._holds.get(hold_id)

    def add_custodian_ack(self, hold_id: str, ack: CustodianAck) -> LegalHold:
        """Attach a custodian acknowledgment to an existing legal hold."""
        hold = self._holds.get(hold_id)
        if hold is None:
            raise KeyError(f"Unknown legal hold '{hold_id}'")
        custodians = [*hold.custodians, ack]
        updated = hold.model_copy(update={"custodians": custodians})
        self._holds[hold_id] = updated
        return updated

    def matching_holds(
        self,
        *,
        org_id: str,
        user_id: str | None = None,
        content: str = "",
        created_at: datetime | None = None,
    ) -> list[LegalHold]:
        """Return active holds matching the item (applies immediately to new data)."""
        ts = created_at or datetime.now(tz=UTC)
        lowered = content.lower()
        matched: list[LegalHold] = []

        for hold in self._holds.values():
            if not hold.active or hold.org_id != org_id:
                continue
            if hold.start_at is not None and ts < hold.start_at:
                continue
            if hold.end_at is not None and ts > hold.end_at:
                continue
            user_match = bool(hold.user_ids) and user_id in hold.user_ids
            kw_match = bool(hold.keywords) and any(
                kw.lower() in lowered for kw in hold.keywords
            )
            unscoped = not hold.user_ids and not hold.keywords
            if user_match or kw_match or unscoped:
                matched.append(hold)
        return matched


__all__ = ["LegalHoldRegistry"]
