"""ChartSpec interactive HTML (Plotly-compatible) and PNG renderer.

Callers: docgen/charts/__init__.py, packages/tools/chart_create.
Constraints: Self-contained offline HTML with embedded SVG and JSON spec.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from packages.docgen.charts.chart_spec import ChartSpec, validate_chart_spec
from packages.docgen.charts.palettes import get_palette
from packages.docgen.charts.render_matplotlib import (
    render_chart_matplotlib,
    render_chart_svg,
)
from packages.docgen.common.theme import get_theme


def render_chart_plotly(
    raw_spec: ChartSpec | Mapping[str, Any],
    output_path: Path,
    *,
    fmt: str = "html",
) -> Path:
    """Render ChartSpec to self-contained interactive HTML or PNG."""
    spec = validate_chart_spec(raw_spec)
    fmt_lower = fmt.strip().lower()
    if fmt_lower == "png":
        return render_chart_matplotlib(spec, output_path, fmt="png")
    if fmt_lower != "html":
        raise ValueError(f"Unsupported format {fmt!r}; expected 'html' or 'png'")

    theme = get_theme(spec.theme)
    palette = get_palette(spec.palette)
    svg = render_chart_svg(spec, theme, palette)
    spec_json = json.dumps(spec.model_dump(mode="json"), ensure_ascii=False)
    html = (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8"/>\n'
        f"<title>{escape(spec.title)}</title>\n"
        f"<style>body{{margin:0;padding:24px;background:{theme.colors.background};"
        f"color:{theme.colors.text};font-family:{theme.fonts.body},sans-serif;}}"
        ".chart-wrap{max-width:960px;margin:auto;}</style>\n</head>\n<body>\n"
        f'<div class="chart-wrap" id="chart-container">{svg}</div>\n'
        f'<script type="application/json" id="chart-spec">{spec_json}</script>\n'
        "</body>\n</html>\n"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path
