"""Product analytics subpackage (PII-free, consent-gated)."""

from __future__ import annotations

from packages.platform.analytics.events import AnalyticsEvent, build_analytics_event
from packages.platform.analytics.sink import AnalyticsSink

__all__ = ["AnalyticsEvent", "AnalyticsSink", "build_analytics_event"]
