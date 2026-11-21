"""Unit tests for packages/docgen/common/theme.py."""

from __future__ import annotations

import pytest

from packages.docgen.common.theme import (
    THEMES,
    contrast_ratio,
    get_theme,
    meets_wcag_aa,
)


def test_all_builtin_themes_pass_wcag_aa_contrast() -> None:
    assert set(THEMES.keys()) == {
        "clean-light",
        "dark-pro",
        "warm-paper",
        "mono",
        "vivid",
    }
    for name, theme in THEMES.items():
        violations = theme.validate_contrast()
        assert violations == [], f"Theme {name} failed contrast: {violations}"
        assert meets_wcag_aa(theme.colors.text, theme.colors.background)


def test_contrast_ratio_and_get_theme_errors() -> None:
    assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0, rel=1e-3)
    assert get_theme(None).name == "clean-light"
    with pytest.raises(ValueError, match="Unknown theme"):
        get_theme("nonexistent-theme")
