"""Partner white-label theme management with automatic WCAG contrast validation."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from packages.contracts.marketplace import WhiteLabelTheme


class ContrastViolationError(ValueError):
    """Raised when foreground/background colors fail WCAG AA contrast (>= 4.5:1)."""


def _linearize(channel_hex: str) -> float:
    c = int(channel_hex, 16) / 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_color: str) -> float:
    """Compute WCAG 2.1 relative luminance for a #RRGGBB hex color."""
    cleaned = hex_color.lstrip("#")
    r = _linearize(cleaned[0:2])
    g = _linearize(cleaned[2:4])
    b = _linearize(cleaned[4:6])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def compute_contrast_ratio(fg_hex: str, bg_hex: str) -> Decimal:
    """Compute WCAG 2.1 contrast ratio between two #RRGGBB colors."""
    l1 = relative_luminance(fg_hex)
    l2 = relative_luminance(bg_hex)
    lighter, darker = max(l1, l2), min(l1, l2)
    ratio = (lighter + 0.05) / (darker + 0.05)
    return Decimal(str(ratio)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass
class WhiteLabelService:
    """Stores and validates partner white-label themes."""

    min_contrast_ratio: Decimal = Decimal("4.50")
    _themes: dict[str, WhiteLabelTheme] = field(default_factory=dict)

    def set_theme(self, theme: WhiteLabelTheme) -> WhiteLabelTheme:
        """Validate WCAG contrast ratio and save the partner's white-label theme."""
        ratio = compute_contrast_ratio(theme.text_hex, theme.background_hex)
        if ratio < self.min_contrast_ratio:
            raise ContrastViolationError(
                f"Contrast ratio {ratio} is below {self.min_contrast_ratio}"
            )
        verified = theme.model_copy(update={"contrast_ratio": ratio})
        self._themes[theme.partner_id] = verified
        return verified

    def get_theme(self, partner_id: str) -> WhiteLabelTheme | None:
        """Retrieve a partner's saved white-label theme."""
        return self._themes.get(partner_id)
