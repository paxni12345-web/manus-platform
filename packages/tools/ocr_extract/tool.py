"""ocr_extract tool: OCR scanned images and PDFs with Thai support and page caps.

Callers: ToolExecutor and agent_core dispatcher.
Constraints: Uses tesseract TSV subprocess or injected OcrProvider; caps PDF pages.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from pypdf import PdfReader

from packages.contracts.errors import ErrorCode
from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.security.path_guard import DEFAULT_WORKSPACE_ROOT, resolve_in_workspace
from packages.tools.base import Tool, ToolContext
from packages.tools.ocr_extract.schema import TOOL_SPEC, OcrExtractArgs

SubprocessRunner = Callable[..., subprocess.CompletedProcess[bytes]]

_LANG_MAP = {"th": "tha", "en": "eng", "th+en": "tha+eng", "en+th": "tha+eng"}


@dataclass(frozen=True, slots=True)
class OcrBlock:
    """Extracted text region with bounding box."""

    text: str
    bbox: tuple[int, int, int, int] = (0, 0, 0, 0)
    confidence: float = 1.0


@runtime_checkable
class OcrProvider(Protocol):
    """Optional OCR backend protocol."""

    async def extract(self, file_path: Path, *, lang: str) -> list[OcrBlock]:
        """Extract text blocks from file_path."""


def _parse_tsv(tsv_text: str) -> list[OcrBlock]:
    blocks: list[OcrBlock] = []
    for line in tsv_text.splitlines()[1:]:
        cols = line.split("\t")
        if len(cols) < 12:
            continue
        text = cols[11].strip()
        if not text:
            continue
        try:
            x, y, w, h = int(cols[6]), int(cols[7]), int(cols[8]), int(cols[9])
            conf = float(cols[10])
        except ValueError:
            x, y, w, h, conf = 0, 0, 0, 0, 0.0
        blocks.append(OcrBlock(text=text, bbox=(x, y, w, h), confidence=conf))
    return blocks


class OcrExtractTool(Tool):
    """Extract text and bounding boxes from images or scanned PDFs."""

    args_model = OcrExtractArgs
    args_schema = OcrExtractArgs

    def __init__(
        self,
        *,
        provider: OcrProvider | None = None,
        runner: SubprocessRunner | None = None,
    ) -> None:
        self._provider = provider
        self._runner = runner

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for ocr_extract."""
        return TOOL_SPEC

    async def run(self, args: OcrExtractArgs, ctx: ToolContext) -> ToolResult:
        """Run OCR on image or PDF, truncating PDFs exceeding args.max_pages."""
        safe_rel = validate_workspace_relative_path(args.path)
        root: str | Path = ctx.workspace_path or DEFAULT_WORKSPACE_ROOT
        target = resolve_in_workspace(safe_rel, root)

        if not target.is_file():
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.NOT_FOUND_FILE,
                    message=f"File not found: {safe_rel}",
                    retryable=False,
                ),
            )

        truncated = False
        total_pages = 1
        pages_processed = 1
        if target.suffix.lower() == ".pdf":
            reader = PdfReader(str(target))
            total_pages = len(reader.pages)
            if total_pages > args.max_pages:
                truncated = True
                pages_processed = args.max_pages
            else:
                pages_processed = total_pages

        provider = self._provider or ctx.extra.get("ocr_provider")
        if provider is not None:
            blocks = await provider.extract(target, lang=args.lang)
        else:
            tess_lang = _LANG_MAP.get(args.lang.lower(), args.lang)
            run_fn: SubprocessRunner = self._runner or subprocess.run
            try:
                res = run_fn(
                    ["tesseract", str(target), "stdout", "-l", tess_lang, "tsv"],
                    capture_output=True,
                    timeout=60,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                return ToolResult(
                    ok=False,
                    error=ToolError(
                        code=ErrorCode.INTERNAL_ERROR,
                        message=f"OCR execution failed: {exc}",
                        retryable=False,
                    ),
                )
            if res.returncode != 0:
                err = res.stderr.decode("utf-8", errors="replace").strip()
                return ToolResult(
                    ok=False,
                    error=ToolError(
                        code=ErrorCode.INTERNAL_ERROR,
                        message=f"tesseract failed: {err or res.returncode}",
                        retryable=False,
                    ),
                )
            blocks = _parse_tsv(res.stdout.decode("utf-8", errors="replace"))

        full_text = " ".join(b.text for b in blocks)
        serialized: list[dict[str, Any]] = [
            {"text": b.text, "bbox": list(b.bbox), "confidence": b.confidence}
            for b in blocks
        ]
        return ToolResult(
            ok=True,
            output={
                "path": safe_rel,
                "lang": args.lang,
                "text": full_text,
                "blocks": serialized,
                "total_pages": total_pages,
                "pages_processed": pages_processed,
                "truncated": truncated,
            },
        )
