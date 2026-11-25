"""Microsoft Sentinel Logs Ingestion API exporter."""

from __future__ import annotations

import json

from packages.enterprise.siem.base import HttpSiemExporter
from packages.enterprise.siem.formats import SiemEvent


class SentinelSiemExporter(HttpSiemExporter):
    """Exports audit events to Microsoft Sentinel DCR ingestion endpoint."""

    def _build_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._secret_value}",
            "Content-Type": "application/json",
        }

    def _build_payload(self, batch: list[SiemEvent]) -> bytes:
        records = [
            {
                "TimeGenerated": event.timestamp.isoformat(),
                "OrgId": event.org_id,
                "EventType": event.event_type,
                "Severity": event.severity,
                "ActorId": event.actor_id,
                "Outcome": event.outcome,
                "Attributes": dict(event.attributes),
            }
            for event in batch
        ]
        return json.dumps(records).encode("utf-8")
