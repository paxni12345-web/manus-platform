"""Unit tests for packages/docgen/pptx/layouts.py."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from packages.docgen.pptx.layouts import LAYOUT_NAMES, render_slide_xml
from packages.docgen.pptx.themes import apply_theme_to_slide


def test_all_ten_layouts_render_valid_xml() -> None:
    assert len(LAYOUT_NAMES) == 10
    style = apply_theme_to_slide("clean-light")
    sample_data = {
        "title": "Demo Slide",
        "subtitle": "Sub",
        "bullets": ["One", "Two"],
        "left": ["Left"],
        "right": ["Right"],
        "image_path": "img.png",
        "caption": "Diagram",
        "rows": [["Col A", "Col B"], ["1", "2"]],
        "quote": "Simplicity is reliability.",
        "author": "Engineer",
        "items": [{"date": "2026", "label": "Launch"}],
    }
    for layout in LAYOUT_NAMES:
        xml_str = render_slide_xml(layout, sample_data, style, chart_r_id="rId1")
        root = ET.fromstring(xml_str)  # noqa: S314
        assert root.tag.endswith("sld")
