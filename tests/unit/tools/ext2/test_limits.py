"""Unit tests for packages.tools.ext2.limits."""

from __future__ import annotations

import pytest

from packages.tools.errors import ToolArgumentError
from packages.tools.ext2.limits import (
    CategoryLimits,
    LimitExceededError,
    enforce_input_limit,
    enforce_output_limit,
    get_limits,
)


def test_get_limits_fallback_and_override() -> None:
    assert get_limits("unknown_cat") == get_limits("general")
    custom = CategoryLimits(10, 20, 5, 64)
    assert get_limits("general", {"general": custom}) == custom


def test_enforce_input_limit_raises_clear_error() -> None:
    overrides = {"tiny": CategoryLimits(5, 100, 10, 64)}
    with pytest.raises(ToolArgumentError, match="exceeds 'tiny' limit \\(5 bytes\\)"):
        enforce_input_limit("123456", "tiny", overrides=overrides)


def test_enforce_output_limit_raises_clear_error() -> None:
    overrides = {"tiny": CategoryLimits(100, 4, 10, 64)}
    with pytest.raises(LimitExceededError, match="exceeds 'tiny' limit \\(4 bytes\\)"):
        enforce_output_limit("12345", "tiny", overrides=overrides)
