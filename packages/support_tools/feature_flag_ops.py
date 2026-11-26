"""Cohort feature-flag toggles and timed kill-switch operations with audit trail.

Callers: On-call support ops and incident mitigation tools.
Constraints: Every toggle requires a non-empty reason and writes an audit record.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode


@dataclass(frozen=True, slots=True)
class FlagRule:
    """Feature flag state for a flag key and target cohort."""

    flag_key: str
    cohort: str
    enabled: bool
    effective_at: datetime
    updated_by: str
    reason: str


@dataclass(frozen=True, slots=True)
class FlagAuditRecord:
    """Immutable audit entry for a feature flag or kill-switch change."""

    audit_id: str
    flag_key: str
    cohort: str
    enabled: bool
    effective_at: datetime
    actor_id: str
    reason: str
    recorded_at: datetime


class FeatureFlagOpsService:
    """Manages cohort-scoped feature flags and scheduled/immediate kill switches."""

    def __init__(self) -> None:
        self._rules: dict[tuple[str, str], FlagRule] = {}
        self._audit: list[FlagAuditRecord] = []

    @property
    def audit_log(self) -> tuple[FlagAuditRecord, ...]:
        """Return immutable snapshot of flag change audit records."""
        return tuple(self._audit)

    def set_flag(
        self,
        flag_key: str,
        *,
        cohort: str = "all",
        enabled: bool,
        actor_id: str,
        reason: str,
        effective_at: datetime | None = None,
        now: datetime | None = None,
    ) -> FlagRule:
        """Set or schedule a feature flag / kill switch for a cohort."""
        if not flag_key.strip() or not reason.strip():
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "flag_key and reason are required"
            )
        ts = now or utc_now()
        eff = effective_at or ts
        rule = FlagRule(
            flag_key=flag_key.strip(),
            cohort=cohort.strip() or "all",
            enabled=enabled,
            effective_at=eff,
            updated_by=actor_id,
            reason=reason.strip(),
        )
        self._rules[(rule.flag_key, rule.cohort)] = rule
        self._audit.append(
            FlagAuditRecord(
                audit_id=new_ulid(),
                flag_key=rule.flag_key,
                cohort=rule.cohort,
                enabled=enabled,
                effective_at=eff,
                actor_id=actor_id,
                reason=rule.reason,
                recorded_at=ts,
            )
        )
        return rule

    def is_enabled(
        self,
        flag_key: str,
        *,
        cohort: str = "all",
        default: bool = True,
        now: datetime | None = None,
    ) -> bool:
        """Evaluate whether a flag is enabled for cohort at `now`."""
        ts = now or utc_now()
        rule = self._rules.get((flag_key.strip(), cohort.strip()))
        if rule is None:
            rule = self._rules.get((flag_key.strip(), "all"))
        if rule is None:
            return default
        if ts < rule.effective_at:
            return default
        return rule.enabled


__all__ = ["FeatureFlagOpsService", "FlagAuditRecord", "FlagRule"]
