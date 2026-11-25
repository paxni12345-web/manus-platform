"""Offline S3 / RFC 5424 syslog file exporter for pull-based SIEM ingestion."""

from __future__ import annotations

from pathlib import Path

from packages.contracts.enterprise import SiemConfig
from packages.enterprise.siem.base import SiemExporter, SiemExportResult
from packages.enterprise.siem.formats import SiemEvent, SiemFormat, format_cef


class S3SyslogExporter(SiemExporter):
    """Writes formatted syslog/CEF/JSONL batches to an offline buffer or directory."""

    def __init__(
        self,
        config: SiemConfig,
        *,
        output_dir: Path | None = None,
        fmt: SiemFormat = SiemFormat.cef,
        max_retries: int = 1,
    ) -> None:
        super().__init__(config, fmt=fmt, max_retries=max_retries)
        self._output_dir = output_dir
        self._batches: list[str] = []

    @property
    def written_batches(self) -> tuple[str, ...]:
        """Return all serialized batches written in memory."""
        return tuple(self._batches)

    def _render_rfc5424(self, batch: list[SiemEvent]) -> str:
        if self.fmt == SiemFormat.cef:
            return "\n".join(
                f"<134>1 {e.timestamp.isoformat()} manus {e.org_id} "
                f"- - - {format_cef(e)}"
                for e in batch
            )
        return self.format_events(batch)

    async def send(self, batch: list[SiemEvent]) -> SiemExportResult:
        """Persist formatted syslog lines to memory and optional output_dir."""
        if not self.config.enabled or not batch:
            return SiemExportResult(
                accepted=0, status_code=200, destination=self.config.endpoint
            )
        payload = self._render_rfc5424(batch)
        self._batches.append(payload)
        if self._output_dir is not None:
            self._output_dir.mkdir(parents=True, exist_ok=True)
            target = self._output_dir / f"siem_{len(self._batches):05d}.log"
            target.write_text(payload + "\n", encoding="utf-8")
        return SiemExportResult(
            accepted=len(batch),
            status_code=200,
            destination=self.config.endpoint,
        )
