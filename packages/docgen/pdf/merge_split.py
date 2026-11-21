"""Merge, split, and rotate PDF files using pypdf.

Callers: docgen/pdf/__init__.py, packages/tools/pdf_create.
Constraints: Uses pypdf.PdfReader and pypdf.PdfWriter; preserves page order.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from pypdf import PdfReader, PdfWriter


def merge_pdfs(input_paths: Sequence[Path], output_path: Path) -> Path:
    """Merge multiple PDF files in order into output_path."""
    if not input_paths:
        raise ValueError("input_paths must not be empty")
    writer = PdfWriter()
    for path in input_paths:
        reader = PdfReader(str(path))
        for page in reader.pages:
            writer.add_page(page)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("wb") as fh:
        writer.write(fh)
    return output_path


def split_pdf(
    input_path: Path,
    output_dir: Path,
    *,
    prefix: str = "page",
) -> list[Path]:
    """Split each page of input_path into separate single-page PDFs."""
    reader = PdfReader(str(input_path))
    output_dir.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []
    for idx, page in enumerate(reader.pages, start=1):
        writer = PdfWriter()
        writer.add_page(page)
        out = output_dir / f"{prefix}_{idx}.pdf"
        with out.open("wb") as fh:
            writer.write(fh)
        outputs.append(out)
    return outputs


def rotate_pdf(
    input_path: Path,
    output_path: Path,
    *,
    degrees: int = 90,
    page_indices: Sequence[int] | None = None,
) -> Path:
    """Rotate selected (or all) pages of input_path by degrees (90, 180, 270)."""
    if degrees % 90 != 0:
        raise ValueError("degrees must be a multiple of 90")
    reader = PdfReader(str(input_path))
    writer = PdfWriter()
    target_set = set(page_indices) if page_indices is not None else None
    for idx, page in enumerate(reader.pages):
        if target_set is None or idx in target_set:
            page.rotate(degrees)
        writer.add_page(page)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("wb") as fh:
        writer.write(fh)
    return output_path
