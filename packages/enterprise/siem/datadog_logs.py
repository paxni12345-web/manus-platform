"""Datadog Logs HTTP intake SIEM exporter."""

from __future__ import annotations

import json

from packages.enterprise.siem.base import HttpSiemExporter
from packages.enterprise.siem.formats import SiemEvent


class DatadogLogsExporter(HttpSiemExporter):
    """Exports audit events to Datadog Logs API v2."""

    def _build_headers(self) -> dict[str, str]:
        return {
            "DD-API-KEY": self._secret_value,
            "Content-Type": "application/json",
        }

    def _build_payload(self, batch: list[SiemEvent]) -> bytes:
        records = [
            {
                "ddsource": "manus-enterprise",
                "service": "manus",
                "status": event.severity,
                "message": event.model_dump(mode="json"),
            }
            for event in batch
        ]
        return json.dumps(records).encode("utf-8")
