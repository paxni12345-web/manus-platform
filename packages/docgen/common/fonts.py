"""Thai and Latin font discovery with deterministic fallback and warnings.

Callers: docgen/pdf, docgen/charts, docgen/pptx, docgen/docx.
Constraints: Scans system/user font directories; returns fallback + warning if missing.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

DEFAULT_FONT_DIRS: Final[tuple[Path, ...]] = (
    Path("/usr/share/fonts"),
    Path("/usr/local/share/fonts"),
    Path.home() / ".local" / "share" / "fonts",
    Path.home() / ".fonts",
)

THAI_FONT_CANDIDATES: Final[tuple[str, ...]] = (
    "Noto Sans Thai",
    "Sarabun",
    "Noto Serif Thai",
    "Garuda",
    "Loma",
    "Waree",
)

LATIN_FONT_CANDIDATES: Final[tuple[str, ...]] = (
    "Inter",
    "Noto Sans",
    "DejaVu Sans",
    "Liberation Sans",
    "FreeSans",
)

_FONT_EXTENSIONS: Final[frozenset[str]] = frozenset({".ttf", ".otf", ".ttc"})


@dataclass(frozen=True, slots=True)
class FontInfo:
    """Discovered font file metadata."""

    family: str
    path: Path


@dataclass(frozen=True, slots=True)
class FontResolution:
    """Result of resolving a requested font family."""

    requested: str
    resolved_family: str
    path: Path | None
    is_fallback: bool
    warning: str | None = None


def _normalize_name(name: str) -> str:
    return "".join(ch for ch in name.lower() if ch.isalnum())


def discover_fonts(font_dirs: Sequence[Path] | None = None) -> list[FontInfo]:
    """Scan font directories for .ttf, .otf, and .ttc font files."""
    dirs = tuple(font_dirs) if font_dirs is not None else DEFAULT_FONT_DIRS
    found: list[FontInfo] = []
    seen: set[Path] = set()
    for root in dirs:
        if not root.is_dir():
            continue
        for file_path in sorted(root.rglob("*")):
            if file_path.suffix.lower() not in _FONT_EXTENSIONS:
                continue
            resolved = file_path.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            family = file_path.stem.replace("-", " ").replace("_", " ")
            found.append(FontInfo(family=family, path=file_path))
    return found


def _match_family(target: str, fonts: Sequence[FontInfo]) -> FontInfo | None:
    norm_target = _normalize_name(target)
    if not norm_target:
        return None
    for font in fonts:
        norm_family = _normalize_name(font.family)
        if norm_family == norm_target or norm_target in norm_family:
            return font
    return None


def resolve_font(
    family: str,
    *,
    thai: bool = False,
    font_dirs: Sequence[Path] | None = None,
) -> FontResolution:
    """Resolve a font family, falling back cleanly with a warning when missing."""
    fonts = discover_fonts(font_dirs)
    direct = _match_family(family, fonts)
    if direct is not None:
        return FontResolution(
            requested=family,
            resolved_family=family,
            path=direct.path,
            is_fallback=False,
        )

    candidates = THAI_FONT_CANDIDATES if thai else LATIN_FONT_CANDIDATES
    for candidate in candidates:
        matched = _match_family(candidate, fonts)
        if matched is not None:
            return FontResolution(
                requested=family,
                resolved_family=candidate,
                path=matched.path,
                is_fallback=True,
                warning=(f"Font {family!r} not found; falling back to {candidate!r}."),
            )

    fallback_name = "DejaVu Sans" if not thai else "Noto Sans Thai"
    return FontResolution(
        requested=family,
        resolved_family=fallback_name,
        path=None,
        is_fallback=True,
        warning=(
            f"Font {family!r} not found on system; using logical fallback "
            f"{fallback_name!r}."
        ),
    )
