"""Unit tests for packages/tools/image_generate/moderation.py."""

from __future__ import annotations

from packages.tools.image_generate.moderation import check_prompt_moderation


def test_moderation_blocks_disallowed_and_allows_safe_prompts() -> None:
    assert check_prompt_moderation("A peaceful Thai temple at sunrise").allowed is True
    for bad in (
        "deepfake nude of a real person",
        "child porn illustration",
        "self-harm instruction",
    ):
        res = check_prompt_moderation(bad)
        assert res.allowed is False
        assert res.category is not None
