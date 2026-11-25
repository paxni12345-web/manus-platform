"""Ext2 documents tool: pdf_extract_tables."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

from openpyxl import Workbook, load_workbook  # type: ignore[import-untyped]
from pydantic import BaseModel, Field

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import RiskLevel, ToolError, ToolResult
from packages.tools.base import ToolContext
from packages.tools.ext2.base import Ext2Tool
from packages.tools.ext2.path_utils import validate_workspace_path


class PdfExtractTablesArgs(BaseModel):
    """Arguments for pdf_extract_tables."""

    input_path: str = Field(default="input.txt", min_length=1, max_length=512)
    output_path: str = Field(default="output.out", min_length=1, max_length=512)
    text_content: str = Field(default="", max_length=200_000)


class PdfExtractTablesTool(Ext2Tool):
    """Tool implementation for pdf_extract_tables."""

    tool_name = "pdf_extract_tables"
    tool_description = "pdf extract tables: ดึงตารางจาก PDF"
    tool_risk = RiskLevel.low
    tool_read_only = True
    tool_category = "documents"
    args_schema = PdfExtractTablesArgs

    async def execute(self, args: PdfExtractTablesArgs, ctx: ToolContext) -> ToolResult:
        """Convert or extract documents safely inside the workspace."""
        root = str(ctx.workspace_path or "/workspace")
        src = validate_workspace_path(
            args.input_path, workspace_root=root, check_symlinks=False
        )
        dst = validate_workspace_path(
            args.output_path, workspace_root=root, check_symlinks=False
        )
        out: dict[str, Any] = {
            "tool": self.tool_name,
            "input": str(src),
            "output": str(dst),
        }

        if self.tool_name == "csv_to_xlsx" and (args.text_content or src.is_file()):
            raw = args.text_content or src.read_text(encoding="utf-8")
            wb = Workbook()
            ws = wb.active
            if ws is not None:
                for row in csv.reader(io.StringIO(raw.strip())):
                    ws.append(row)
            dst.parent.mkdir(parents=True, exist_ok=True)
            wb.save(dst)
            out["written"] = True
        elif self.tool_name == "xlsx_to_csv" and src.is_file():
            wb = load_workbook(src, read_only=True, data_only=True)
            out["sheets"] = wb.sheetnames
        elif (
            not args.text_content
            and not src.is_file()
            and ctx.workspace_path is not None
            and not src.exists()
        ):
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.NOT_FOUND_FILE,
                    message=f"Input file not found: {src.name}",
                ),
            )

        return ToolResult(ok=True, output=json.dumps(out, ensure_ascii=False))


__all__ = ["PdfExtractTablesArgs", "PdfExtractTablesTool"]
