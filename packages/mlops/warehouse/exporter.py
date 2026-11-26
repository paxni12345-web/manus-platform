"""Parquet-framed analytics warehouse exporter rejecting PII and raw content."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from packages.mlops.capture.store import ObjectStoreAdapter, encode_parquet_frame

FORBIDDEN_WAREHOUSE_COLUMNS: frozenset[str] = frozenset(
    {
        "email",
        "phone",
        "raw_text",
        "raw_content",
        "prompt_text",
        "prompt",
        "response",
        "content",
        "citizen_id",
        "ssn",
        "user_id",
        "api_key",
    }
)


class ForbiddenWarehouseColumnError(ValueError):
    """Raised when an analytics export contains raw content or PII columns."""


@dataclass(frozen=True, slots=True)
class WarehouseExportResult:
    """Summary of an exported analytics parquet object."""

    table_name: str
    version: int
    storage_key: str
    row_count: int
    columns: tuple[str, ...]


@dataclass(slots=True)
class WarehouseExporter:
    """Exports sanitized analytics tables to region-scoped parquet-framed storage."""

    object_store: ObjectStoreAdapter = field(default_factory=ObjectStoreAdapter)

    def export_table(
        self,
        *,
        table_name: str,
        version: int,
        region: str,
        rows: tuple[dict[str, Any], ...],
    ) -> WarehouseExportResult:
        """Validate columns against PII/raw blocklist and write PAR1 parquet bytes."""
        all_cols: set[str] = set()
        for row in rows:
            all_cols.update(str(k).lower() for k in row.keys())

        forbidden = sorted(all_cols & FORBIDDEN_WAREHOUSE_COLUMNS)
        if forbidden:
            raise ForbiddenWarehouseColumnError(
                f"Forbidden raw/PII columns in warehouse export: {forbidden}"
            )

        payload: dict[str, object] = {
            "table": table_name,
            "version": version,
            "rows": list(rows),
        }
        frame = encode_parquet_frame(payload)
        storage_key = self.object_store.put(
            region=region,
            key=f"warehouse/{table_name}/v{version}.parquet",
            data=frame,
        )
        return WarehouseExportResult(
            table_name=table_name,
            version=version,
            storage_key=storage_key,
            row_count=len(rows),
            columns=tuple(sorted(all_cols)),
        )
