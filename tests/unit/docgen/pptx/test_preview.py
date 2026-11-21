"""Unit tests for packages/docgen/pptx/preview.py."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from packages.docgen.pptx.preview import render_pptx_previews


def test_preview_renders_png_per_slide_with_mocked_binaries(tmp_path: Path) -> None:
    pptx_file = tmp_path / "sample.pptx"
    pptx_file.write_bytes(b"PK-DUMMY")
    out_dir = tmp_path / "previews"

    def fake_runner(
        cmd: list[str], **_kwargs: Any
    ) -> subprocess.CompletedProcess[bytes]:
        if cmd[0] == "libreoffice":
            (out_dir / "sample.pdf").write_bytes(b"%PDF-1.4")
        elif cmd[0] == "pdftoppm":
            (out_dir / "slide-1.png").write_bytes(b"\x89PNG")
            (out_dir / "slide-2.png").write_bytes(b"\x89PNG")
        return subprocess.CompletedProcess(cmd, 0, b"", b"")

    res = render_pptx_previews(pptx_file, out_dir, runner=fake_runner)
    assert res.ok is True
    assert len(res.image_paths) == 2
    assert res.image_paths[0].name == "slide-1.png"
