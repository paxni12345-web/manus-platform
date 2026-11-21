"""Render .pptx slides to PNG previews via LibreOffice / pdftoppm for visual QA.

Callers: Builtin pptx skill and unit tests.
Constraints: Uses subprocess without shell=True; <= 280 LOC; mypy strict.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any


def render_preview(
    pptx_path: Path,
    out_dir: Path,
    *,
    runner: Callable[[list[str]], int] | None = None,
) -> dict[str, Any]:
    """Convert pptx_path to PDF/PNG previews in out_dir and return generated paths."""
    if not pptx_path.is_file():
        raise FileNotFoundError(f"PPTX file not found: {pptx_path}")
    out_dir.mkdir(parents=True, exist_ok=True)

    if runner is not None:
        code = runner(
            [
                "soffice",
                "--headless",
                "--convert-to",
                "png",
                "--outdir",
                str(out_dir),
                str(pptx_path),
            ]
        )
        if code != 0:
            raise RuntimeError(f"Preview renderer exited with code {code}")
    else:
        soffice = shutil.which("soffice") or shutil.which("libreoffice")
        if soffice is None:
            raise RuntimeError(
                "LibreOffice (soffice) is not installed in this environment"
            )
        proc = subprocess.run(  # noqa: S603
            [
                soffice,
                "--headless",
                "--convert-to",
                "png",
                "--outdir",
                str(out_dir),
                str(pptx_path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"LibreOffice failed: {proc.stderr.strip()}")

    images = sorted(str(p) for p in out_dir.glob("*.png"))
    return {
        "file": str(pptx_path),
        "out_dir": str(out_dir),
        "images": images,
        "count": len(images),
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint printing JSON preview manifest."""
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 2:
        print("Usage: render_preview.py <deck.pptx> <out_dir>", file=sys.stderr)
        return 2
    result = render_preview(Path(args[0]), Path(args[1]))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
