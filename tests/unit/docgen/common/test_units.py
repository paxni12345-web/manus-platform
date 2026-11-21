"""Unit tests for packages/docgen/common/units.py."""

from __future__ import annotations

import pytest

from packages.docgen.common.units import (
    cm_to_emu,
    cm_to_pt,
    emu_to_cm,
    emu_to_pt,
    inch_to_emu,
    parse_length_pt,
    pt_to_cm,
    pt_to_emu,
    pt_to_px,
    px_to_pt,
)


def test_unit_conversions_are_accurate() -> None:
    assert pt_to_emu(1.0) == 12_700
    assert emu_to_pt(12_700) == pytest.approx(1.0)
    assert inch_to_emu(1.0) == 914_400
    assert cm_to_emu(1.0) == 360_000
    assert emu_to_cm(360_000) == pytest.approx(1.0)
    assert pt_to_px(72.0) == pytest.approx(96.0)
    assert px_to_pt(96.0) == pytest.approx(72.0)
    assert pt_to_cm(cm_to_pt(2.54)) == pytest.approx(2.54)


def test_parse_length_pt() -> None:
    assert parse_length_pt("12pt") == pytest.approx(12.0)
    assert parse_length_pt("1in") == pytest.approx(72.0)
    assert parse_length_pt("96px") == pytest.approx(72.0)
    assert parse_length_pt("2.54cm") == pytest.approx(72.0)
    with pytest.raises(ValueError, match="Unsupported length"):
        parse_length_pt("10xx")
