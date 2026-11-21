"""Unit tests for packages/skills/builtin/pptx/scripts/render_preview.py."""

from __future__ import annotations

from pathlib import Path

from packages.skills.builtin.pptx.scripts.render_preview import render_preview


def test_render_preview_collects_generated_pngs(tmp_path: Path) -> None:
    deck = tmp_path / "deck.pptx"
    deck.write_bytes(b"mock-pptx")
    out_dir = tmp_path / "previews"

    def fake_runner(cmd: list[str]) -> int:
        assert "--convert-to" in cmd
        (out_dir / "slide1.png").write_bytes(b"png-1")
        (out_dir / "slide2.png").write_bytes(b"png-2")
        return 0

    report = render_preview(deck, out_dir, runner=fake_runner)
    assert report["count"] == 2
    assert len(report["images"]) == 2
