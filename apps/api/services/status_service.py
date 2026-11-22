"""API service aggregating public dependency health and user feature flags.

Callers: apps.api.routers.status.
Constraints: Never leaks internal hostnames, credentials, or stack traces.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from packages.platform.feature_flags.rules import FlagContext
from packages.platform.feature_flags.service import FeatureFlagService
from packages.platform.status import PlatformStatusReport, ProbeFn, aggregate_status


class StatusService:
    """Computes sanitized public system status and per-user feature flags."""

    def __init__(
        self,
        *,
        probes: Mapping[str, ProbeFn] | None = None,
        flag_service: FeatureFlagService | None = None,
    ) -> None:
        self._probes = dict(probes or {})
        self._flag_service = flag_service

    async def get_public_status(self) -> PlatformStatusReport:
        """Aggregate dependency health checks into a sanitized public report."""
        return await aggregate_status(self._probes)

    async def get_user_flags(
        self,
        *,
        keys: Iterable[str],
        user_id: str,
        org_id: str | None = None,
        plan_id: str | None = None,
    ) -> dict[str, bool]:
        """Evaluate feature flags for the authenticated user context."""
        if self._flag_service is None:
            return {k: False for k in keys}
        ctx = FlagContext(user_id=user_id, org_id=org_id, plan_id=plan_id)
        return {k: await self._flag_service.is_enabled(k, context=ctx) for k in keys}


__all__ = ["StatusService"]
