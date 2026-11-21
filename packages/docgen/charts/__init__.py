"""Declarative chart specifications, colorblind-safe palettes, and renderers.

Callers: packages/docgen/__init__.py, packages/tools/chart_create.
Constraints: Supports SVG/PNG/HTML with Thai-safe fonts and Okabe-Ito palettes.
"""

from __future__ import annotations

from packages.docgen.charts.chart_spec import (
    ChartSeriesSpec,
    ChartSpec,
    validate_chart_spec,
)
from packages.docgen.charts.palettes import (
    PALETTES,
    get_palette,
    palette_min_rgb_distance,
)
from packages.docgen.charts.render_matplotlib import render_chart_matplotlib
from packages.docgen.charts.render_plotly import render_chart_plotly

__all__ = [
    "PALETTES",
    "ChartSeriesSpec",
    "ChartSpec",
    "get_palette",
    "palette_min_rgb_distance",
    "render_chart_matplotlib",
    "render_chart_plotly",
    "validate_chart_spec",
]
