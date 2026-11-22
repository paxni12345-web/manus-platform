"""Tests for ImageDownscaleStrategy."""

from __future__ import annotations

from packages.context.ext2.strategies.base import ContextItem, ContextState, apply_plan
from packages.context.ext2.strategies.image_downscale import ImageDownscaleStrategy


def test_image_downscale_keeps_latest_image_intact() -> None:
    """Older images are downscaled/captioned while the latest image is untouched."""
    state = ContextState(
        items=[
            ContextItem(
                item_id="img-1",
                role="user",
                content="img1-data",
                tokens=500,
                step=1,
                kind="image",
                metadata={"caption": "Login screen"},
            ),
            ContextItem(
                item_id="img-2",
                role="user",
                content="img2-data",
                tokens=500,
                step=2,
                kind="image",
                metadata={"caption": "Dashboard chart"},
            ),
            ContextItem(
                item_id="img-3",
                role="user",
                content="img3-latest",
                tokens=500,
                step=3,
                kind="image",
                metadata={"caption": "Final error modal"},
            ),
        ]
    )
    strategy = ImageDownscaleStrategy(keep_recent_images=1, downscaled_tokens=64)
    plan = strategy.plan(state, budget=700)
    new_state = apply_plan(state, plan)

    assert new_state.total_tokens() <= 700
    assert new_state.items[-1].item_id == "img-3"
    assert new_state.items[-1].kind == "image"
    assert new_state.items[-1].effective_tokens() == 500
    assert new_state.items[0].kind in {"image_downscaled", "image_caption"}
