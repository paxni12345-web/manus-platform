"""Connector deprecation and sunset lifecycle helpers.

Callers: catalog_builder, ConnectorService, UI notifications.
Constraints: Excludes sunset connectors from UI proposals; emits notices for linked
users.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from packages.connectors.spec_engine.schema import ConnectorSpecFile


@dataclass(frozen=True, slots=True)
class DeprecationNotice:
    """User-facing notice for a deprecated or sunsetting connector."""

    connector_id: str
    sunset_at: str | None
    replacement_id: str | None
    message: str


def is_deprecated(spec: ConnectorSpecFile) -> bool:
    """Return True if the connector is marked deprecated."""
    return bool(spec.deprecation and spec.deprecation.deprecated)


def is_sunset(spec: ConnectorSpecFile, *, now: datetime | None = None) -> bool:
    """Return True if the connector has passed its sunset_at timestamp."""
    if not spec.deprecation or not spec.deprecation.sunset_at:
        return False
    current = now or datetime.now(UTC)
    sunset_dt = datetime.fromisoformat(
        spec.deprecation.sunset_at.replace("Z", "+00:00")
    )
    if sunset_dt.tzinfo is None:
        sunset_dt = sunset_dt.replace(tzinfo=UTC)
    return current >= sunset_dt


def filter_active_specs(
    specs: list[ConnectorSpecFile], *, now: datetime | None = None
) -> list[ConnectorSpecFile]:
    """Return specs that are not past sunset (safe to offer in UI)."""
    return [s for s in specs if not is_sunset(s, now=now)]


def build_deprecation_notices(
    specs: list[ConnectorSpecFile],
    linked_connector_ids: set[str] | frozenset[str],
) -> list[DeprecationNotice]:
    """Build deprecation notices for connectors currently linked by a user."""
    notices: list[DeprecationNotice] = []
    for spec in specs:
        if spec.id not in linked_connector_ids:
            continue
        if not is_deprecated(spec) or spec.deprecation is None:
            continue
        msg = spec.deprecation.notice or (
            f"Connector '{spec.id}' is deprecated"
            + (
                f"; migrate to '{spec.deprecation.replacement_id}'"
                if spec.deprecation.replacement_id
                else ""
            )
        )
        notices.append(
            DeprecationNotice(
                connector_id=spec.id,
                sunset_at=spec.deprecation.sunset_at,
                replacement_id=spec.deprecation.replacement_id,
                message=msg,
            )
        )
    return notices


__all__ = [
    "DeprecationNotice",
    "build_deprecation_notices",
    "filter_active_specs",
    "is_deprecated",
    "is_sunset",
]
