"""Render PPTX slides to PNG preview images via LibreOffice -> PDF -> pdftoppm.

Callers: packages/tools/pptx_create, docgen/pptx/__init__.py.
Constraints: Timeout-guarded subprocess calls; kills process on timeout.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True)
class PreviewResult:
    """Result of rendering PPTX slides to PNG preview files."""

    ok: bool
    image_paths: list[Path] = field(default_factory=list)
    error: str | None = None


SubprocessRunner = Callable[..., subprocess.CompletedProcess[bytes]]


def render_pptx_previews(
    pptx_path: Path,
    output_dir: Path,
    *,
    timeout_s: int = 60,
    runner: SubprocessRunner | None = None,
) -> PreviewResult:
    """Convert pptx_path to PDF with LibreOffice and render each page as PNG."""
    if not pptx_path.is_file():
        return PreviewResult(ok=False, error=f"PPTX file not found: {pptx_path}")

    output_dir.mkdir(parents=True, exist_ok=True)
    run_fn: SubprocessRunner = runner or subprocess.run

    try:
        lo_res = run_fn(
            [
                "libreoffice",
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                str(output_dir),
                str(pptx_path),
            ],
            capture_output=True,
            timeout=timeout_s,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return PreviewResult(ok=False, error=f"LibreOffice conversion failed: {exc}")

    if lo_res.returncode != 0:
        err = lo_res.stderr.decode("utf-8", errors="replace").strip()
        return PreviewResult(
            ok=False, error=f"LibreOffice error: {err or lo_res.returncode}"
        )

    pdf_path = output_dir / f"{pptx_path.stem}.pdf"
    prefix = output_dir / "slide"
    try:
        ppm_res = run_fn(
            ["pdftoppm", "-png", "-r", "150", str(pdf_path), str(prefix)],
            capture_output=True,
            timeout=timeout_s,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return PreviewResult(ok=False, error=f"pdftoppm failed: {exc}")

    if ppm_res.returncode != 0:
        err = ppm_res.stderr.decode("utf-8", errors="replace").strip()
        return PreviewResult(
            ok=False, error=f"pdftoppm error: {err or ppm_res.returncode}"
        )

    images = sorted(output_dir.glob("slide-*.png"))
    return PreviewResult(ok=True, image_paths=images)
