"""Accessible WCAG-AA document themes and contrast ratio utilities.

Callers: docgen/pptx, docgen/docx, docgen/pdf, docgen/charts, docgen/html_report.
Constraints: All 5 built-in themes pass WCAG AA contrast (>= 4.5:1) for body text.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) == 3:
        cleaned = "".join(ch * 2 for ch in cleaned)
    if len(cleaned) != 6:
        raise ValueError(f"Invalid hex color: {hex_color!r}")
    return int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16)


def _relative_luminance(hex_color: str) -> float:
    r, g, b = _hex_to_rgb(hex_color)
    channels: list[float] = []
    for c in (r, g, b):
        srgb = c / 255.0
        channels.append(
            srgb / 12.92 if srgb <= 0.03928 else ((srgb + 0.055) / 1.055) ** 2.4
        )
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    """Return the WCAG 2.1 contrast ratio between two hex colors (1.0 to 21.0)."""
    lum1 = _relative_luminance(fg_hex)
    lum2 = _relative_luminance(bg_hex)
    lighter = max(lum1, lum2)
    darker = min(lum1, lum2)
    return (lighter + 0.05) / (darker + 0.05)


def meets_wcag_aa(fg_hex: str, bg_hex: str, *, large_text: bool = False) -> bool:
    """Return True if fg_hex on bg_hex meets WCAG AA (>=4.5 normal, >=3.0 large)."""
    threshold = 3.0 if large_text else 4.5
    return contrast_ratio(fg_hex, bg_hex) >= threshold


@dataclass(frozen=True, slots=True)
class ThemeColors:
    """Semantic color palette for a document theme."""

    background: str
    surface: str
    text: str
    muted: str
    primary: str
    secondary: str
    accent: str
    border: str


@dataclass(frozen=True, slots=True)
class ThemeFonts:
    """Font families for headings, body, and monospace code."""

    heading: str
    body: str
    mono: str = "DejaVu Sans Mono"


@dataclass(frozen=True, slots=True)
class ThemeSpacing:
    """Base spacing and typography scale in points."""

    margin_pt: float = 54.0
    gap_pt: float = 12.0
    body_size_pt: float = 11.0
    heading_scale: float = 1.35


@dataclass(frozen=True, slots=True)
class Theme:
    """Complete document theme combining colors, fonts, and spacing."""

    name: str
    colors: ThemeColors
    fonts: ThemeFonts
    spacing: ThemeSpacing = ThemeSpacing()

    def validate_contrast(self) -> list[str]:
        """Return a list of WCAG AA contrast violations for this theme."""
        violations: list[str] = []
        pairs = [
            ("text/background", self.colors.text, self.colors.background),
            ("text/surface", self.colors.text, self.colors.surface),
            ("muted/background", self.colors.muted, self.colors.background),
            ("primary/background", self.colors.primary, self.colors.background),
        ]
        for label, fg, bg in pairs:
            ratio = contrast_ratio(fg, bg)
            if ratio < 4.5:
                violations.append(f"{label} contrast {ratio:.2f} < 4.50")
        return violations


THEMES: Final[dict[str, Theme]] = {
    "clean-light": Theme(
        name="clean-light",
        colors=ThemeColors(
            background="#FFFFFF",
            surface="#F8FAFC",
            text="#0F172A",
            muted="#475569",
            primary="#1D4ED8",
            secondary="#0F766E",
            accent="#B45309",
            border="#CBD5E1",
        ),
        fonts=ThemeFonts(heading="Noto Sans Thai", body="Sarabun"),
    ),
    "dark-pro": Theme(
        name="dark-pro",
        colors=ThemeColors(
            background="#0F172A",
            surface="#1E293B",
            text="#F8FAFC",
            muted="#CBD5E1",
            primary="#60A5FA",
            secondary="#34D399",
            accent="#FBBF24",
            border="#334155",
        ),
        fonts=ThemeFonts(heading="Noto Sans Thai", body="Sarabun"),
    ),
    "warm-paper": Theme(
        name="warm-paper",
        colors=ThemeColors(
            background="#FAF7F2",
            surface="#F2ECE1",
            text="#1C1917",
            muted="#57534E",
            primary="#9A3412",
            secondary="#115E59",
            accent="#854D0E",
            border="#D6D3D1",
        ),
        fonts=ThemeFonts(heading="Noto Sans Thai", body="Sarabun"),
    ),
    "mono": Theme(
        name="mono",
        colors=ThemeColors(
            background="#FFFFFF",
            surface="#F4F4F5",
            text="#18181B",
            muted="#52525B",
            primary="#27272A",
            secondary="#3F3F46",
            accent="#09090B",
            border="#D4D4D8",
        ),
        fonts=ThemeFonts(heading="Noto Sans Thai", body="Sarabun"),
    ),
    "vivid": Theme(
        name="vivid",
        colors=ThemeColors(
            background="#FFFFFF",
            surface="#F5F3FF",
            text="#1E1B4B",
            muted="#4338CA",
            primary="#6D28D9",
            secondary="#047857",
            accent="#BE185D",
            border="#DDD6FE",
        ),
        fonts=ThemeFonts(heading="Noto Sans Thai", body="Sarabun"),
    ),
}


def get_theme(name: str | None = None) -> Theme:
    """Return a built-in Theme by name, defaulting to 'clean-light'."""
    key = (name or "clean-light").strip().lower()
    if key not in THEMES:
        available = ", ".join(sorted(THEMES))
        raise ValueError(f"Unknown theme {name!r}. Available: {available}")
    return THEMES[key]
