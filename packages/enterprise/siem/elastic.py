"""Elasticsearch / Elastic Cloud bulk NDJSON SIEM exporter."""

from __future__ import annotations

import json

import httpx

from packages.contracts.enterprise import SiemConfig
from packages.enterprise.siem.base import HttpSiemExporter
from packages.enterprise.siem.formats import SiemEvent, SiemFormat


class ElasticSiemExporter(HttpSiemExporter):
    """Exports audit events to Elasticsearch _bulk endpoint."""

    def __init__(
        self,
        config: SiemConfig,
        *,
        index_name: str = "manus-audit",
        secret_value: str = "",
        fmt: SiemFormat = SiemFormat.jsonl,
        max_retries: int = 3,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(
            config,
            secret_value=secret_value,
            fmt=fmt,
            max_retries=max_retries,
            transport=transport,
        )
        self._index_name = index_name

    def _build_headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/x-ndjson"}
        if self._secret_value:
            headers["Authorization"] = f"ApiKey {self._secret_value}"
        return headers

    def _build_payload(self, batch: list[SiemEvent]) -> bytes:
        lines: list[str] = []
        for event in batch:
            lines.append(
                json.dumps(
                    {"index": {"_index": self._index_name, "_id": event.event_id}}
                )
            )
            lines.append(event.model_dump_json())
        return ("\n".join(lines) + "\n").encode("utf-8")
