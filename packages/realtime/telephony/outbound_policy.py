"""Outbound calling policy enforcing quiet hours, DNC, daily cap, and approvals."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time


@dataclass(frozen=True, slots=True)
class OutboundPolicyConfig:
    """Policy limits for automated outbound calling."""

    quiet_start: time = time(20, 0)
    quiet_end: time = time(8, 0)
    daily_cap: int = 100
    dnc_numbers: frozenset[str] = field(default_factory=frozenset)


class OutboundCallPolicy:
    """Enforces Rule #17 outbound telephony compliance checks."""

    def __init__(self, config: OutboundPolicyConfig | None = None) -> None:
        self.config = config or OutboundPolicyConfig()
        self._daily_counts: dict[str, int] = {}
        self._approved_campaigns: set[str] = set()

    def approve_campaign(self, campaign_id: str) -> None:
        """Mark an outbound campaign as explicitly approved."""
        if not campaign_id.strip():
            raise ValueError("campaign_id must be non-empty")
        self._approved_campaigns.add(campaign_id)

    def is_quiet_hours(self, local_dt: datetime) -> bool:
        """Return True if local_dt falls within configured quiet hours."""
        t = local_dt.time()
        if self.config.quiet_start > self.config.quiet_end:
            return t >= self.config.quiet_start or t < self.config.quiet_end
        return self.config.quiet_start <= t < self.config.quiet_end

    def check_allowed(
        self,
        *,
        to_number: str,
        campaign_id: str,
        local_dt: datetime,
    ) -> tuple[bool, str]:
        """Validate campaign approval, DNC list, quiet hours, and daily cap."""
        if campaign_id not in self._approved_campaigns:
            return False, "campaign_not_approved"
        if to_number in self.config.dnc_numbers:
            return False, "dnc_listed"
        if self.is_quiet_hours(local_dt):
            return False, "quiet_hours"
        day_key = f"{campaign_id}:{local_dt.date().isoformat()}"
        if self._daily_counts.get(day_key, 0) >= self.config.daily_cap:
            return False, "daily_cap_exceeded"
        return True, "allowed"

    def authorize_and_count(
        self,
        *,
        to_number: str,
        campaign_id: str,
        local_dt: datetime,
    ) -> None:
        """Raise PermissionError if blocked; otherwise increment daily call count."""
        allowed, reason = self.check_allowed(
            to_number=to_number, campaign_id=campaign_id, local_dt=local_dt
        )
        if not allowed:
            raise PermissionError(f"Outbound call blocked: {reason}")
        day_key = f"{campaign_id}:{local_dt.date().isoformat()}"
        self._daily_counts[day_key] = self._daily_counts.get(day_key, 0) + 1
