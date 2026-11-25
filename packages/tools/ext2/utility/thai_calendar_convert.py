"""Ext2 utility tool: thai_calendar_convert."""

from __future__ import annotations

import ast
import json
import math
import operator
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import RiskLevel, ToolError, ToolResult
from packages.tools.base import ToolContext
from packages.tools.ext2.base import Ext2Tool

_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}
_THAI_HOLIDAYS = {
    "2026-01-01": "New Year's Day",
    "2026-04-13": "Songkran",
    "2026-12-05": "Father's Day",
}


def _safe_eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _safe_eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return float(_OPS[type(node.op)](_safe_eval(node.left), _safe_eval(node.right)))
    raise ValueError("Unsupported math expression")


class ThaiCalendarConvertArgs(BaseModel):
    """Arguments for thai_calendar_convert."""

    expression: str = Field(default="1 + 1", max_length=256)
    start_date: str = Field(default="2026-01-01", max_length=32)
    end_date: str = Field(default="2026-01-02", max_length=32)
    from_tz: str = Field(default="UTC", max_length=64)
    to_tz: str = Field(default="Asia/Bangkok", max_length=64)
    value: float = 1.0
    lat1: float = 13.7563
    lon1: float = 100.5018
    lat2: float = 18.7883
    lon2: float = 98.9853
    be_year: int = Field(default=2569, ge=1000, le=4000)


class ThaiCalendarConvertTool(Ext2Tool):
    """Tool implementation for thai_calendar_convert."""

    tool_name = "thai_calendar_convert"
    tool_description = "thai calendar convert: แปลง พ.ศ./ค.ศ./จันทรคติโดยประมาณ"
    tool_risk = RiskLevel.low
    tool_read_only = True
    tool_category = "utility"
    args_schema = ThaiCalendarConvertArgs

    async def execute(
        self, args: ThaiCalendarConvertArgs, ctx: ToolContext
    ) -> ToolResult:
        """Evaluate safe deterministic utility computation for thai_calendar_convert."""
        _ = ctx
        out: dict[str, Any] = {"tool": self.tool_name}

        if self.tool_name == "math_eval":
            try:
                out["value"] = _safe_eval(ast.parse(args.expression, mode="eval"))
            except (ValueError, SyntaxError, ZeroDivisionError) as exc:
                return ToolResult(
                    ok=False,
                    error=ToolError(code=ErrorCode.VALIDATION_ERROR, message=str(exc)),
                )
        elif self.tool_name == "date_diff":
            d1, d2 = (
                date.fromisoformat(args.start_date),
                date.fromisoformat(args.end_date),
            )
            out["days"] = (d2 - d1).days
        elif self.tool_name == "timezone_convert":
            dt = datetime.fromisoformat(
                args.start_date
                if "T" in args.start_date
                else f"{args.start_date}T12:00:00"
            ).replace(tzinfo=ZoneInfo(args.from_tz))
            out["converted"] = dt.astimezone(ZoneInfo(args.to_tz)).isoformat()
        elif self.tool_name == "thai_calendar_convert":
            out["be_year"] = args.be_year
            out["ce_year"] = args.be_year - 543
        elif self.tool_name == "holiday_lookup_th":
            out["holidays"] = _THAI_HOLIDAYS
        elif self.tool_name == "geo_distance":
            r = 6371.0
            p1, p2 = math.radians(args.lat1), math.radians(args.lat2)
            dp, dl = (
                math.radians(args.lat2 - args.lat1),
                math.radians(args.lon2 - args.lon1),
            )
            a = (
                math.sin(dp / 2) ** 2
                + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
            )
            out["km"] = round(2 * r * math.asin(math.sqrt(a)), 3)
        elif self.tool_name == "unit_convert":
            out["cm"] = round(args.value * 100.0, 4)
        else:
            out["status"] = "ok"

        return ToolResult(ok=True, output=json.dumps(out, ensure_ascii=False))


__all__ = ["ThaiCalendarConvertArgs", "ThaiCalendarConvertTool"]
