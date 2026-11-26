"""Unit tests for WarehouseExporter PII/raw column rejection."""

from __future__ import annotations

import pytest

from packages.mlops.capture.store import decode_parquet_frame
from packages.mlops.warehouse.exporter import (
    ForbiddenWarehouseColumnError,
    WarehouseExporter,
)


def test_exporter_rejects_forbidden_pii_and_raw_columns() -> None:
    exporter = WarehouseExporter()
    for bad_col in ("email", "phone", "raw_content", "prompt_text", "citizen_id"):
        with pytest.raises(ForbiddenWarehouseColumnError):
            exporter.export_table(
                table_name="task_metrics",
                version=1,
                region="ap-southeast-1",
                rows=({"task_id": "t1", bad_col: "sensitive"},),
            )


def test_exporter_writes_parquet_frame_for_clean_metrics() -> None:
    exporter = WarehouseExporter()
    res = exporter.export_table(
        table_name="task_metrics",
        version=1,
        region="ap-southeast-1",
        rows=({"task_id": "t1", "outcome": "success", "step_count": 4},),
    )
    assert res.row_count == 1
    raw = exporter.object_store.get(
        region="ap-southeast-1", storage_key=res.storage_key
    )
    decoded = decode_parquet_frame(raw)
    assert decoded["table"] == "task_metrics"
    assert decoded["version"] == 1
