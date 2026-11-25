"""Ext2 media tool: qr_decode."""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import RiskLevel, ToolError, ToolResult
from packages.tools.base import ToolContext
from packages.tools.ext2.base import Ext2Tool
from packages.tools.ext2.path_utils import validate_workspace_path


class QrDecodeArgs(BaseModel):
    """Arguments for qr_decode."""

    input_path: str = Field(default="media_in.bin", min_length=1, max_length=512)
    output_path: str | None = Field(default="media_out.bin", max_length=512)
    width: int = Field(default=800, ge=1, le=8192)
    height: int = Field(default=600, ge=1, le=8192)
    start_s: float = Field(default=0.0, ge=0.0)
    end_s: float = Field(default=10.0, gt=0.0)
    text: str = Field(default="", max_length=2000)


class QrDecodeTool(Ext2Tool):
    """Tool implementation for qr_decode."""

    tool_name = "qr_decode"
    tool_description = "qr decode: อ่าน QR"
    tool_risk = RiskLevel.low
    tool_read_only = True
    tool_category = "media"
    args_schema = QrDecodeArgs

    async def execute(self, args: QrDecodeArgs, ctx: ToolContext) -> ToolResult:
        """Prepare bounded sandbox media transformation plan for qr_decode."""
        root = str(ctx.workspace_path or "/workspace")
        src = validate_workspace_path(
            args.input_path, workspace_root=root, check_symlinks=False
        )
        if args.end_s <= args.start_s and self.tool_name in (
            "video_trim",
            "audio_trim",
        ):
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.VALIDATION_ERROR, message="end_s must exceed start_s"
                ),
            )

        out: dict[str, Any] = {
            "tool": self.tool_name,
            "input_path": str(src),
            "output_path": str(
                validate_workspace_path(
                    args.output_path, workspace_root=root, check_symlinks=False
                )
            )
            if args.output_path
            else None,
            "dimensions": [args.width, args.height],
        }
        if self.tool_name == "qr_generate" and args.text:
            out["payload_len"] = len(args.text)
        return ToolResult(ok=True, output=json.dumps(out, ensure_ascii=False))


__all__ = ["QrDecodeArgs", "QrDecodeTool"]
