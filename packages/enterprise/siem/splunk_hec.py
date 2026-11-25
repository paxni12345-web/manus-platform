"""Splunk HTTP Event Collector (HEC) SIEM exporter."""

from __future__ import annotations

import json

from packages.enterprise.siem.base import HttpSiemExporter
from packages.enterprise.siem.formats import SiemEvent


class SplunkHecExporter(HttpSiemExporter):
    """Exports audit events to Splunk HEC using token authentication."""

    def _build_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Splunk {self._secret_value}",
            "Content-Type": "application/json",
        }

    def _build_payload(self, batch: list[SiemEvent]) -> bytes:
        lines = [
            json.dumps(
                {
                    "time": event.timestamp.timestamp(),
                    "sourcetype": "_json",
                    "event": event.model_dump(mode="json"),
                }
            )
            for event in batch
        ]
        return "\n".join(lines).encode("utf-8")
