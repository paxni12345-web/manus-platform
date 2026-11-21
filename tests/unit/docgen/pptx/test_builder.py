"""Unit tests for packages/docgen/pptx/builder.py."""

from __future__ import annotations

import zipfile
from pathlib import Path

from packages.docgen.pptx.builder import DeckBuilder


def test_deck_builder_creates_openable_pptx_with_matching_slide_count(
    tmp_path: Path,
) -> None:
    out = tmp_path / "deck.pptx"
    spec = {
        "title": "Q4 Review",
        "theme": "clean-light",
        "slides": [
            {
                "layout": "title",
                "title": "Q4 Review",
                "subtitle": "2026",
                "notes": "Intro",
            },
            {
                "layout": "bullets",
                "title": "Highlights",
                "bullets": ["Revenue +20%", "Latency -30%"],
                "notes": "Key metrics",
            },
            {
                "layout": "chart",
                "title": "Growth",
                "chart": {
                    "kind": "bar",
                    "title": "Sales",
                    "categories": ["Jan", "Feb"],
                    "series": [{"name": "TH", "values": [12, 18]}],
                },
            },
        ],
    }
    DeckBuilder().build(spec, out)
    assert out.is_file()

    with zipfile.ZipFile(out, "r") as zf:
        names = set(zf.namelist())
        assert "ppt/presentation.xml" in names
        assert "ppt/slides/slide1.xml" in names
        assert "ppt/slides/slide2.xml" in names
        assert "ppt/slides/slide3.xml" in names
        assert "ppt/notesSlides/notesSlide1.xml" in names
        assert "ppt/charts/chart1.xml" in names
        assert "Intro" in zf.read("ppt/notesSlides/notesSlide1.xml").decode("utf-8")
