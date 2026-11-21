"""Unit tests for packages/docgen/pptx/themes.py."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from packages.docgen.pptx.themes import apply_theme_to_slide, build_theme_xml


def test_theme_colors_and_fonts_applied_to_pptx_xml() -> None:
    style = apply_theme_to_slide("dark-pro")
    assert style.bg_hex == "0F172A"
    assert style.heading_font == "Noto Sans Thai"

    xml_str = build_theme_xml("dark-pro")
    root = ET.fromstring(xml_str)  # noqa: S314
    assert root.attrib["name"] == "dark-pro"
    assert "0F172A" in xml_str
    assert "Noto Sans Thai" in xml_str
