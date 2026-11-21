"""Artifact thumbnail generator for images, PDF, PPTX, and DOCX files.

Callers: packages/docgen/__init__.py.
Constraints: Generates PNG thumbnails using Pillow/pdftoppm/LibreOffice with fallback.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from packages.docgen.common.images import prepare_image

SubprocessRunner = Callable[..., subprocess.CompletedProcess[bytes]]


@dataclass(slots=True)
class ThumbnailResult:
    """Result of generating a UI thumbnail for a document or image."""

    ok: bool
    thumbnail_path: Path | None = None
    error: str | None = None


def generate_thumbnail(
    source_path: Path,
    output_path: Path,
    *,
    max_width: int = 400,
    max_height: int = 300,
    timeout_s: int = 30,
    runner: SubprocessRunner | None = None,
) -> ThumbnailResult:
    """Generate a PNG thumbnail for image, PDF, PPTX, or DOCX files."""
    if not source_path.is_file():
        return ThumbnailResult(ok=False, error=f"Source not found: {source_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    ext = source_path.suffix.lower()

    if ext in {".png", ".jpg", ".jpeg", ".gif"}:
        try:
            prep = prepare_image(
                source_path, max_width=max_width, max_height=max_height
            )
            output_path.write_bytes(prep.data)
            return ThumbnailResult(ok=True, thumbnail_path=output_path)
        except ValueError as exc:
            return ThumbnailResult(ok=False, error=str(exc))

    run_fn: SubprocessRunner = runner or subprocess.run
    pdf_source = source_path
    if ext in {".pptx", ".docx", ".xlsx"}:
        try:
            lo_res = run_fn(
                [
                    "libreoffice",
                    "--headless",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    str(output_path.parent),
                    str(source_path),
                ],
                capture_output=True,
                timeout=timeout_s,
                check=False,
            )
            if lo_res.returncode != 0:
                return ThumbnailResult(ok=False, error="LibreOffice conversion failed")
            pdf_source = output_path.parent / f"{source_path.stem}.pdf"
        except (OSError, subprocess.TimeoutExpired) as exc:
            return ThumbnailResult(ok=False, error=f"LibreOffice error: {exc}")

    if pdf_source.suffix.lower() == ".pdf":
        prefix = output_path.with_suffix("")
        try:
            ppm_res = run_fn(
                [
                    "pdftoppm",
                    "-png",
                    "-f",
                    "1",
                    "-l",
                    "1",
                    "-singlefile",
                    str(pdf_source),
                    str(prefix),
                ],
                capture_output=True,
                timeout=timeout_s,
                check=False,
            )
            if ppm_res.returncode != 0:
                return ThumbnailResult(ok=False, error="pdftoppm failed")
            candidate = prefix.with_suffix(".png")
            if candidate != output_path and candidate.is_file():
                candidate.replace(output_path)
            return ThumbnailResult(ok=True, thumbnail_path=output_path)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return ThumbnailResult(ok=False, error=f"pdftoppm error: {exc}")

    return ThumbnailResult(ok=False, error=f"Unsupported file type: {ext}")
