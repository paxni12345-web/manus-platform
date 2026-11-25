"""Base SiemExporter interface and shared offline HTTP exporter."""

from __future__ import annotations

from abc import ABC, abstractmethod

import httpx
from pydantic import BaseModel, ConfigDict

from packages.contracts.enterprise import SiemConfig
from packages.enterprise.siem.formats import SiemEvent, SiemFormat, format_batch


class SiemDeliveryError(RuntimeError):
    """Raised when SIEM export fails after retries or receives an error status."""


class SiemExportResult(BaseModel):
    """Result returned by a SiemExporter batch send."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    accepted: int
    status_code: int
    destination: str


class SiemExporter(ABC):
    """Abstract interface for SIEM destination adapters."""

    def __init__(
        self,
        config: SiemConfig,
        *,
        fmt: SiemFormat = SiemFormat.jsonl,
        max_retries: int = 3,
    ) -> None:
        self.config = config
        self.fmt = fmt
        self.max_retries = max_retries

    def format_events(self, batch: list[SiemEvent]) -> str:
        """Serialize events using the configured SiemFormat."""
        return format_batch(batch, self.fmt)

    @abstractmethod
    async def send(self, batch: list[SiemEvent]) -> SiemExportResult:
        """Send a batch of SiemEvents to the configured SIEM destination."""


class HttpSiemExporter(SiemExporter):
    """Shared offline-capable HTTP SIEM exporter using httpx.AsyncClient."""

    def __init__(
        self,
        config: SiemConfig,
        *,
        secret_value: str = "",
        fmt: SiemFormat = SiemFormat.jsonl,
        max_retries: int = 3,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(config, fmt=fmt, max_retries=max_retries)
        self._secret_value = secret_value
        self._transport = transport

    def _build_headers(self) -> dict[str, str]:
        return {"Content-Type": "application/json"}

    def _build_payload(self, batch: list[SiemEvent]) -> bytes:
        return self.format_events(batch).encode("utf-8")

    async def send(self, batch: list[SiemEvent]) -> SiemExportResult:
        """POST formatted batch to config.endpoint with bounded retries."""
        if not self.config.enabled:
            return SiemExportResult(
                accepted=0, status_code=204, destination=self.config.endpoint
            )
        if not batch:
            return SiemExportResult(
                accepted=0, status_code=200, destination=self.config.endpoint
            )

        last_exc: Exception | None = None
        async with httpx.AsyncClient(transport=self._transport, timeout=5.0) as client:
            for _ in range(max(1, self.max_retries)):
                try:
                    resp = await client.post(
                        self.config.endpoint,
                        content=self._build_payload(batch),
                        headers=self._build_headers(),
                    )
                    if 200 <= resp.status_code < 300:
                        return SiemExportResult(
                            accepted=len(batch),
                            status_code=resp.status_code,
                            destination=self.config.endpoint,
                        )
                    last_exc = SiemDeliveryError(
                        f"SIEM {self.config.siem_type} returned HTTP {resp.status_code}"
                    )
                except httpx.HTTPError as exc:
                    last_exc = exc
        raise SiemDeliveryError(
            f"SIEM export to {self.config.endpoint} failed: {last_exc}"
        )
