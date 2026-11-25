"""Ext2 files tool: large_file_head_tail."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import tarfile
import zipfile
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import RiskLevel, ToolError, ToolResult
from packages.tools.base import ToolContext
from packages.tools.ext2.base import Ext2Tool
from packages.tools.ext2.path_utils import validate_workspace_path

_MAX_ARCHIVE_BYTES = 10 * 1024 * 1024


class LargeFileHeadTailArgs(BaseModel):
    """Arguments for large_file_head_tail."""

    path: str = Field(default=".", min_length=1, max_length=512)
    target_path: str | None = Field(default=None, max_length=512)
    pattern: str = Field(default="", max_length=256)
    dry_run: bool = True
    algorithm: str = Field(default="sha256", pattern="^(sha256|md5)$")
    limit: int = Field(default=50, ge=1, le=1000)


class LargeFileHeadTailTool(Ext2Tool):
    """Tool implementation for large_file_head_tail."""

    tool_name = "large_file_head_tail"
    tool_description = "large file head tail: อ่านหัว/ท้ายไฟล์ใหญ่"
    tool_risk = RiskLevel.low
    tool_read_only = True
    tool_category = "files"
    args_schema = LargeFileHeadTailArgs

    async def execute(
        self, args: LargeFileHeadTailArgs, ctx: ToolContext
    ) -> ToolResult:
        """Execute safe workspace-contained file operation for large_file_head_tail."""
        root = str(ctx.workspace_path or "/workspace")
        src = validate_workspace_path(
            args.path, workspace_root=root, check_symlinks=False
        )
        dst = (
            validate_workspace_path(
                args.target_path, workspace_root=root, check_symlinks=False
            )
            if args.target_path
            else None
        )
        out: dict[str, Any] = {"tool": self.tool_name, "path": str(src)}

        if self.tool_name == "file_hash" and src.is_file():
            raw = src.read_bytes()
            digest = (
                hashlib.sha256(raw).hexdigest()
                if args.algorithm == "sha256"
                else hashlib.md5(raw, usedforsecurity=False).hexdigest()
            )
            out["digest"] = digest
        elif self.tool_name == "file_type_detect" and src.is_file():
            head = src.read_bytes()[:16]
            out["kind"] = (
                "pdf"
                if head.startswith(b"%PDF")
                else ("zip" if head.startswith(b"PK") else "text_or_binary")
            )
        elif self.tool_name == "file_tree" and src.exists():
            entries = sorted(
                p.name for p in (src.iterdir() if src.is_dir() else [src])
            )[: args.limit]
            out["entries"] = entries
        elif self.tool_name == "file_dedupe" and src.is_dir():
            seen: dict[str, list[str]] = {}
            for p in sorted(src.rglob("*")):
                if p.is_file():
                    h = hashlib.sha256(p.read_bytes()).hexdigest()
                    seen.setdefault(h, []).append(p.name)
            out["duplicates"] = [v for v in seen.values() if len(v) > 1]
        elif self.tool_name == "file_search_content" and src.exists():
            matches: list[str] = []
            files = (
                [src] if src.is_file() else [p for p in src.rglob("*") if p.is_file()]
            )
            for p in files[: args.limit]:
                txt = p.read_text(encoding="utf-8", errors="ignore")
                if args.pattern and re.search(args.pattern, txt):
                    matches.append(p.name)
            out["matches"] = matches
        elif self.tool_name == "zip_create" and dst is not None and src.exists():
            with zipfile.ZipFile(dst, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                if src.is_file():
                    zf.write(src, arcname=src.name)
                else:
                    for p in sorted(src.rglob("*")):
                        if p.is_file():
                            zf.write(p, arcname=str(p.relative_to(src)))
            out["created"] = str(dst)
        elif self.tool_name in ("zip_extract", "archive_list") and src.is_file():
            with zipfile.ZipFile(src, "r") as zf:
                infos = zf.infolist()
                total_uncomp = sum(i.file_size for i in infos)
                if total_uncomp > _MAX_ARCHIVE_BYTES or any(
                    ".." in Path(i.filename).parts or i.filename.startswith("/")
                    for i in infos
                ):
                    return ToolResult(
                        ok=False,
                        error=ToolError(
                            code=ErrorCode.PATH_TRAVERSAL,
                            message="Unsafe zip archive rejected",
                        ),
                    )
                out["members"] = [i.filename for i in infos]
                if self.tool_name == "zip_extract" and dst is not None:
                    dst.mkdir(parents=True, exist_ok=True)
                    for info in infos:
                        if not info.is_dir():
                            rel_out = dst / info.filename
                            rel_out.parent.mkdir(parents=True, exist_ok=True)
                            rel_out.write_bytes(zf.read(info.filename))
        elif self.tool_name == "tar_extract" and src.is_file():
            with tarfile.open(src, "r:*") as tf:
                members = tf.getmembers()
                if any(
                    ".." in Path(m.name).parts or m.name.startswith("/")
                    for m in members
                ):
                    return ToolResult(
                        ok=False,
                        error=ToolError(
                            code=ErrorCode.PATH_TRAVERSAL,
                            message="Unsafe tar path rejected",
                        ),
                    )
                out["members"] = [m.name for m in members]
        elif self.tool_name == "csv_profile" and src.is_file():
            rows = list(csv.reader(io.StringIO(src.read_text(encoding="utf-8"))))
            out["rows"] = len(rows)
            out["columns"] = rows[0] if rows else []
        elif (
            self.tool_name in ("large_file_head_tail", "json_lines_stream")
            and src.is_file()
        ):
            lines = src.read_text(encoding="utf-8", errors="ignore").splitlines()
            out["lines"] = lines[: args.limit]
        else:
            out["status"] = "dry_run" if args.dry_run else "completed"

        return ToolResult(ok=True, output=json.dumps(out, ensure_ascii=False))


__all__ = ["LargeFileHeadTailArgs", "LargeFileHeadTailTool"]
