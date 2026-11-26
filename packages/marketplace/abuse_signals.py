"""Marketplace abuse signal detector: fake reviews, rank abuse, install spikes."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class AbuseSignal:
    """Detected marketplace manipulation or anomalous activity signal."""

    signal_type: str
    listing_id: str
    severity: str
    detail: str


@dataclass(frozen=True)
class ReviewEvent:
    """Lightweight review event inspected for brigading or bot patterns."""

    listing_id: str
    author_id: str
    rating: int
    created_at: datetime
    ip_prefix: str = ""


@dataclass(frozen=True)
class InstallEvent:
    """Lightweight install event inspected for abnormal burst patterns."""

    listing_id: str
    workspace_id: str
    created_at: datetime


def detect_abuse_signals(
    *,
    listing_id: str,
    reviews: list[ReviewEvent],
    installs: list[InstallEvent],
    window_minutes: int = 10,
    review_burst_threshold: int = 5,
    install_burst_threshold: int = 20,
) -> list[AbuseSignal]:
    """Inspect recent review and install events for manipulation patterns."""
    signals: list[AbuseSignal] = []
    listing_reviews = [r for r in reviews if r.listing_id == listing_id]
    listing_installs = [i for i in installs if i.listing_id == listing_id]

    if listing_reviews:
        latest = max(r.created_at for r in listing_reviews)
        cutoff = latest - timedelta(minutes=window_minutes)
        recent_reviews = [r for r in listing_reviews if r.created_at >= cutoff]
        if len(recent_reviews) >= review_burst_threshold:
            signals.append(
                AbuseSignal(
                    signal_type="review_burst",
                    listing_id=listing_id,
                    severity="high",
                    detail=f"{len(recent_reviews)} reviews within {window_minutes}m",
                )
            )
        by_ip: dict[str, int] = {}
        for rev in listing_reviews:
            if rev.ip_prefix:
                by_ip[rev.ip_prefix] = by_ip.get(rev.ip_prefix, 0) + 1
        for prefix, count in by_ip.items():
            if count >= 3:
                signals.append(
                    AbuseSignal(
                        signal_type="coordinated_ip_reviews",
                        listing_id=listing_id,
                        severity="high",
                        detail=f"{count} reviews from same subnet {prefix}",
                    )
                )

    if listing_installs:
        latest_i = max(i.created_at for i in listing_installs)
        cutoff_i = latest_i - timedelta(minutes=window_minutes)
        recent_installs = [i for i in listing_installs if i.created_at >= cutoff_i]
        if len(recent_installs) >= install_burst_threshold:
            signals.append(
                AbuseSignal(
                    signal_type="install_spike",
                    listing_id=listing_id,
                    severity="medium",
                    detail=f"{len(recent_installs)} installs within {window_minutes}m",
                )
            )
    return signals
