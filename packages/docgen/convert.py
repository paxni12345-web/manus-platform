"""Timeout-guarded document format converter (docx <-> pdf <-> md <-> html).

Callers: packages/docgen/__init__.py, packages/tools/file_convert.
Constraints: Kills child process on timeout; supports LibreOffice and pandoc.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final

SUPPORTED_CONVERSIONS: Final[frozenset[tuple[str, str]]] = frozenset(
    {
        ("docx", "pdf"),
        ("docx", "md"),
        ("docx", "html"),
        ("pptx", "pdf"),
        ("xlsx", "pdf"),
        ("md", "docx"),
        ("md", "html"),
        ("md", "pdf"),
        ("html", "docx"),
        ("html", "md"),
        ("html", "pdf"),
    }
)


@dataclass(slots=True)
class ConvertResult:
    """Result of a document format conversion."""

    ok: bool
    output_path: Path | None = None
    error: str | None = None
    timed_out: bool = False


ProcessFactory = Callable[..., subprocess.Popen[bytes]]


def convert_document(
    source_path: Path,
    target_ext: str,
    *,
    output_dir: Path | None = None,
    timeout_s: int = 60,
    popen_factory: ProcessFactory | None = None,
) -> ConvertResult:
    """Convert source_path to target_ext using LibreOffice or pandoc with timeout."""
    if not source_path.is_file():
        return ConvertResult(ok=False, error=f"Source file not found: {source_path}")

    src_ext = source_path.suffix.lstrip(".").lower()
    dst_ext = target_ext.lstrip(".").lower()
    if (src_ext, dst_ext) not in SUPPORTED_CONVERSIONS:
        return ConvertResult(
            ok=False, error=f"Unsupported conversion: {src_ext} -> {dst_ext}"
        )

    out_dir = output_dir or source_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{source_path.stem}.{dst_ext}"

    if dst_ext == "pdf" and src_ext in {"docx", "pptx", "xlsx"}:
        cmd = [
            "libreoffice",
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(out_dir),
            str(source_path),
        ]
    else:
        cmd = ["pandoc", str(source_path), "-o", str(out_path)]

    factory: ProcessFactory = popen_factory or subprocess.Popen
    try:
        proc = factory(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as exc:
        return ConvertResult(ok=False, error=f"Failed to launch {cmd[0]}: {exc}")

    try:
        _stdout, stderr = proc.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        return ConvertResult(
            ok=False,
            error=f"Conversion timed out after {timeout_s}s",
            timed_out=True,
        )

    if proc.returncode != 0:
        err = stderr.decode("utf-8", errors="replace").strip()
        return ConvertResult(
            ok=False, error=f"{cmd[0]} failed ({proc.returncode}): {err}"
        )
    return ConvertResult(ok=True, output_path=out_path)
