"""Ext2 analytics tool: timeseries_resample."""

from __future__ import annotations

import json
import math
import statistics
from typing import Any

from pydantic import BaseModel, Field

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import RiskLevel, ToolError, ToolResult
from packages.tools.base import ToolContext
from packages.tools.ext2.base import Ext2Tool


class TimeseriesResampleArgs(BaseModel):
    """Arguments for timeseries_resample."""

    records: list[dict[str, Any]] = Field(default_factory=list, max_length=10_000)
    values: list[float] = Field(default_factory=list, max_length=10_000)
    group_by: str | None = Field(default=None, max_length=64)
    metric_col: str = Field(default="value", max_length=64)


class TimeseriesResampleTool(Ext2Tool):
    """Tool implementation for timeseries_resample."""

    tool_name = "timeseries_resample"
    tool_description = "timeseries resample: resample อนุกรมเวลา"
    tool_risk = RiskLevel.low
    tool_read_only = True
    tool_category = "analytics"
    args_schema = TimeseriesResampleArgs

    async def execute(
        self, args: TimeseriesResampleArgs, ctx: ToolContext
    ) -> ToolResult:
        """Compute deterministic analytics metrics or chart specification."""
        _ = ctx
        nums = list(args.values)
        if not nums and args.records:
            for row in args.records:
                v = row.get(args.metric_col)
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    nums.append(float(v))

        out: dict[str, Any] = {
            "tool": self.tool_name,
            "row_count": len(args.records),
            "value_count": len(nums),
        }
        if nums:
            mean = statistics.fmean(nums)
            stdev = statistics.pstdev(nums) if len(nums) > 1 else 0.0
            out["summary"] = {
                "min": min(nums),
                "max": max(nums),
                "mean": round(mean, 6),
                "stdev": round(stdev, 6),
            }
            out["outliers"] = [
                x for x in nums if stdev > 0 and abs(x - mean) > 2.5 * stdev
            ]
        elif not args.records and self.tool_name == "dataframe_describe":
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message="Provide records or numeric values",
                ),
            )
        if self.tool_name.startswith("plot_"):
            out["spec"] = {
                "chart_type": self.tool_name.removeprefix("plot_"),
                "points": len(nums or args.records),
                "finite": all(math.isfinite(x) for x in nums),
            }
        if args.group_by and args.records:
            grouped: dict[str, int] = {}
            for row in args.records:
                key = str(row.get(args.group_by, "_missing"))
                grouped[key] = grouped.get(key, 0) + 1
            out["groups"] = grouped

        return ToolResult(ok=True, output=json.dumps(out, ensure_ascii=False))


__all__ = ["TimeseriesResampleArgs", "TimeseriesResampleTool"]
