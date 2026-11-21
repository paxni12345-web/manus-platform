"""data_profile tool: profile CSV, XLSX, and Parquet files.

Callers: ToolExecutor and agent_core dispatcher.
Constraints: Uses stdlib csv + openpyxl natively; optional pandas for Parquet.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Any

from openpyxl import load_workbook  # type: ignore[import-untyped]

from packages.contracts.errors import ErrorCode
from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.security.path_guard import DEFAULT_WORKSPACE_ROOT, resolve_in_workspace
from packages.tools.base import Tool, ToolContext
from packages.tools.data_profile.schema import TOOL_SPEC, DataProfileArgs


def _coerce_cell(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, (int, float, bool)):
        return None if isinstance(val, float) and math.isnan(val) else val
    s = str(val).strip()
    if s == "":
        return None
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        return s


def _load_rows(path: Path) -> tuple[list[str], list[list[Any]]]:
    ext = path.suffix.lower()
    if ext == ".csv":
        with path.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.reader(fh)
            all_rows = list(reader)
        if not all_rows:
            return [], []
        headers = [str(h) for h in all_rows[0]]
        rows = [[_coerce_cell(c) for c in r] for r in all_rows[1:]]
        return headers, rows
    if ext in {".xlsx", ".xls"}:
        wb = load_workbook(path, read_only=True, data_only=True)
        try:
            ws = wb.active
            if ws is None:
                return [], []
            raw_rows = list(ws.iter_rows(values_only=True))
        finally:
            wb.close()
        if not raw_rows:
            return [], []
        headers = [str(h or f"col_{i}") for i, h in enumerate(raw_rows[0])]
        rows = [[_coerce_cell(c) for c in r] for r in raw_rows[1:]]
        return headers, rows
    if ext == ".parquet":
        import pandas as pd  # type: ignore[import-untyped]

        df = pd.read_parquet(path)
        headers = [str(c) for c in df.columns]
        rows = [[_coerce_cell(v) for v in row] for row in df.itertuples(index=False)]
        return headers, rows
    raise ValueError(f"Unsupported dataset format: {ext or 'unknown'}")


def _infer_dtype(values: list[Any]) -> str:
    non_null = [v for v in values if v is not None]
    if not non_null:
        return "null"
    if all(isinstance(v, bool) for v in non_null):
        return "bool"
    if all(isinstance(v, int) and not isinstance(v, bool) for v in non_null):
        return "int64"
    if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in non_null):
        return "float64"
    return "string"


class DataProfileTool(Tool):
    """Profile structure, nulls, duplicates, and basic statistics of tabular files."""

    args_model = DataProfileArgs
    args_schema = DataProfileArgs

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for data_profile."""
        return TOOL_SPEC

    async def run(self, args: DataProfileArgs, ctx: ToolContext) -> ToolResult:
        """Load dataset and compute column-level profile summary."""
        safe_rel = validate_workspace_relative_path(args.path)
        root: str | Path = ctx.workspace_path or DEFAULT_WORKSPACE_ROOT
        target = resolve_in_workspace(safe_rel, root)

        if not target.is_file():
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.NOT_FOUND_FILE,
                    message=f"Dataset not found: {safe_rel}",
                    retryable=False,
                ),
            )

        try:
            headers, rows = _load_rows(target)
        except Exception as exc:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message=f"Failed to load dataset: {exc}",
                    retryable=False,
                ),
            )

        seen: set[tuple[Any, ...]] = set()
        dup_count = 0
        for row in rows:
            key = tuple(row)
            if key in seen:
                dup_count += 1
            else:
                seen.add(key)

        columns: list[dict[str, Any]] = []
        for idx, col in enumerate(headers):
            vals = [row[idx] if idx < len(row) else None for row in rows]
            non_null = [v for v in vals if v is not None]
            dtype = _infer_dtype(vals)
            info: dict[str, Any] = {
                "name": col,
                "dtype": dtype,
                "null_count": len(vals) - len(non_null),
                "unique_count": len(set(non_null)),
            }
            if dtype in {"int64", "float64"} and non_null:
                nums = [float(v) for v in non_null]
                info["min"] = min(nums)
                info["max"] = max(nums)
                info["mean"] = round(sum(nums) / len(nums), 4)
            columns.append(info)

        sample: list[dict[str, Any]] = [
            {
                col: (row[idx] if idx < len(row) else None)
                for idx, col in enumerate(headers)
            }
            for row in rows[: args.sample_rows]
        ]
        return ToolResult(
            ok=True,
            output={
                "path": safe_rel,
                "row_count": len(rows),
                "column_count": len(headers),
                "duplicate_rows": dup_count,
                "columns": columns,
                "sample": sample,
            },
        )
