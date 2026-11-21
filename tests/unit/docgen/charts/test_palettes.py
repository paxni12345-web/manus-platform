"""Unit tests for packages/docgen/charts/palettes.py."""

from __future__ import annotations

from packages.docgen.charts.palettes import (
    PALETTES,
    get_palette,
    palette_min_rgb_distance,
)


def test_colorblind_palettes_have_distinct_colors() -> None:
    for name in PALETTES:
        colors = get_palette(name)
        assert len(colors) >= 7
        assert palette_min_rgb_distance(colors) >= 60.0
