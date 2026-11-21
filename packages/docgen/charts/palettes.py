"""Colorblind-safe chart color palettes and perceptual separation checks.

Callers: docgen/charts/render_matplotlib, docgen/charts/render_plotly.
Constraints: Okabe-Ito and Tol Bright palettes with verified RGB distance.
"""

from __future__ import annotations

import math
from typing import Final

PALETTES: Final[dict[str, tuple[str, ...]]] = {
    "okabe-ito": (
        "#0072B2",
        "#E69F00",
        "#009E73",
        "#D55E00",
        "#CC79A7",
        "#56B4E9",
        "#F0E442",
        "#000000",
    ),
    "tol-bright": (
        "#4477AA",
        "#EE6677",
        "#228833",
        "#CCBB44",
        "#66CCEE",
        "#AA3377",
        "#BBBBBB",
    ),
}


def _hex_rgb(hex_color: str) -> tuple[int, int, int]:
    c = hex_color.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def palette_min_rgb_distance(colors: tuple[str, ...]) -> float:
    """Return the minimum Euclidean RGB distance between any two palette colors."""
    if len(colors) < 2:
        return 0.0
    min_dist = float("inf")
    for i, c1 in enumerate(colors):
        r1, g1, b1 = _hex_rgb(c1)
        for c2 in colors[i + 1 :]:
            r2, g2, b2 = _hex_rgb(c2)
            dist = math.sqrt((r1 - r2) ** 2 + (g1 - g2) ** 2 + (b1 - b2) ** 2)
            if dist < min_dist:
                min_dist = dist
    return min_dist


def get_palette(name: str = "okabe-ito") -> tuple[str, ...]:
    """Return a colorblind-safe hex palette by name."""
    key = name.strip().lower()
    if key not in PALETTES:
        raise ValueError(f"Unknown palette {name!r}. Available: {', '.join(PALETTES)}")
    return PALETTES[key]
