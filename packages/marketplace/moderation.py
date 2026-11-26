"""Marketplace abuse reporting, content moderation, and listing suspension."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.marketplace import Listing, ListingStatus
from packages.marketplace.listings import ListingStore


@dataclass(frozen=True)
class AbuseReport:
    """User-submitted report against a marketplace listing."""

    id: str
    listing_id: str
    reporter_id: str
    category: str
    details: str
    created_at: datetime = field(default_factory=utc_now)
    resolved: bool = False
    resolution_action: str | None = None


@dataclass
class ModerationService:
    """Handles abuse reports and immediate suspension/reinstatement of listings."""

    listings: ListingStore
    _reports: dict[str, AbuseReport] = field(default_factory=dict)

    def file_report(
        self,
        *,
        listing_id: str,
        reporter_id: str,
        category: str,
        details: str,
    ) -> AbuseReport:
        """Record an abuse report against an existing listing."""
        self.listings.get(listing_id)
        report = AbuseReport(
            id=new_ulid(),
            listing_id=listing_id,
            reporter_id=reporter_id,
            category=category,
            details=details,
        )
        self._reports[report.id] = report
        return report

    def suspend_listing(
        self, listing_id: str, *, moderator_id: str, reason: str
    ) -> Listing:
        """Immediately suspend a listing so it disappears from search."""
        if not reason.strip():
            raise ValueError("Suspension reason is required")
        updated = self.listings.set_status(listing_id, ListingStatus.suspended)
        for rid, rep in list(self._reports.items()):
            if rep.listing_id == listing_id and not rep.resolved:
                self._reports[rid] = AbuseReport(
                    id=rep.id,
                    listing_id=rep.listing_id,
                    reporter_id=rep.reporter_id,
                    category=rep.category,
                    details=rep.details,
                    created_at=rep.created_at,
                    resolved=True,
                    resolution_action=f"suspended_by:{moderator_id}:{reason}",
                )
        return updated

    def reinstate_listing(self, listing_id: str) -> Listing:
        """Reinstate a suspended listing back to published."""
        return self.listings.set_status(listing_id, ListingStatus.published)

    def open_reports(self) -> list[AbuseReport]:
        """Return all unresolved abuse reports."""
        return [r for r in self._reports.values() if not r.resolved]
