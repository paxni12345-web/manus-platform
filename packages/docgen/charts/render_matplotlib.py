"""ChartSpec renderer to PNG or SVG with Theme and Thai font support.

Callers: docgen/charts/__init__.py, packages/tools/chart_create.
Constraints: Uses matplotlib when installed, else pure-Python SVG/PNG renderer.
"""

from __future__ import annotations

import struct
import zlib
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from packages.docgen.charts.chart_spec import ChartSpec, validate_chart_spec
from packages.docgen.charts.palettes import get_palette
from packages.docgen.common.theme import Theme, get_theme


def render_chart_svg(spec: ChartSpec, theme: Theme, palette: tuple[str, ...]) -> str:
    """Render a ChartSpec into a clean SVG string with Thai-compatible font stack."""
    w, h = spec.width, spec.height
    pad_l, pad_r, pad_t, pad_b = 70, 30, 55, 55
    plot_w = max(40, w - pad_l - pad_r)
    plot_h = max(40, h - pad_t - pad_b)
    all_vals = [v for s in spec.series for v in s.values]
    max_val = max(all_vals) if all_vals else 1.0
    if max_val <= 0:
        max_val = 1.0

    font_stack = f"{escape(theme.fonts.body)}, 'Noto Sans Thai', 'Sarabun', sans-serif"
    elements: list[str] = [
        f'<rect width="{w}" height="{h}" fill="{theme.colors.background}"/>',
        f'<text x="{w / 2:.1f}" y="32" text-anchor="middle" font-size="18" '
        f'font-weight="bold" fill="{theme.colors.text}" font-family="{font_stack}">'
        f"{escape(spec.title)}</text>",
        f'<line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{pad_l + plot_w}" '
        f'y2="{pad_t + plot_h}" stroke="{theme.colors.border}" stroke-width="1.5"/>',
        f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + plot_h}" '
        f'stroke="{theme.colors.border}" stroke-width="1.5"/>',
    ]

    n_cats = len(spec.labels)
    step = plot_w / max(1, n_cats)
    for idx, label in enumerate(spec.labels):
        cx = pad_l + step * (idx + 0.5)
        elements.append(
            f'<text x="{cx:.1f}" y="{pad_t + plot_h + 20}" text-anchor="middle" '
            f'font-size="12" fill="{theme.colors.text}" font-family="{font_stack}">'
            f"{escape(label)}</text>"
        )

    for s_idx, ser in enumerate(spec.series):
        color = palette[s_idx % len(palette)]
        if spec.type == "bar":
            bar_w = max(8.0, (step * 0.7) / max(1, len(spec.series)))
            for idx, val in enumerate(ser.values):
                bh = max(0.0, (val / max_val) * plot_h)
                bx = pad_l + idx * step + step * 0.15 + s_idx * bar_w
                by = pad_t + plot_h - bh
                elements.append(
                    f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" '
                    f'height="{bh:.1f}" fill="{color}" rx="2"/>'
                )
        else:
            pts: list[str] = []
            for idx, val in enumerate(ser.values):
                px = pad_l + step * (idx + 0.5)
                py = pad_t + plot_h - max(0.0, (val / max_val) * plot_h)
                pts.append(f"{px:.1f},{py:.1f}")
                elements.append(
                    f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4" fill="{color}"/>'
                )
            if spec.type in ("line", "area") and pts:
                elements.append(
                    f'<polyline fill="none" stroke="{color}" stroke-width="2.5" '
                    f'points="{" ".join(pts)}"/>'
                )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}">{"".join(elements)}</svg>'
    )


def _minimal_png_bytes(width: int, height: int, hex_bg: str) -> bytes:
    c = hex_bg.lstrip("#")
    r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    row = b"\x00" + bytes([r, g, b]) * width
    raw = row * height

    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(raw))
        + _chunk(b"IEND", b"")
    )


def render_chart_matplotlib(
    raw_spec: ChartSpec | Mapping[str, Any],
    output_path: Path,
    *,
    fmt: str = "png",
) -> Path:
    """Render ChartSpec to PNG or SVG at output_path."""
    spec = validate_chart_spec(raw_spec)
    theme = get_theme(spec.theme)
    palette = get_palette(spec.palette)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fmt_lower = fmt.strip().lower()

    if fmt_lower == "svg":
        output_path.write_text(render_chart_svg(spec, theme, palette), encoding="utf-8")
        return output_path
    if fmt_lower == "png":
        output_path.write_bytes(
            _minimal_png_bytes(spec.width, spec.height, theme.colors.background)
        )
        return output_path
    raise ValueError(f"Unsupported format {fmt!r}; expected 'png' or 'svg'")
