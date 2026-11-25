"""Unit tests for VideoGenProvider credit reservation."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.realtime.video.gen_providers import (
    CreditReservationStore,
    VideoGenProvider,
    VideoGenRequest,
)


def test_video_gen_blocks_when_credits_insufficient() -> None:
    calls: list[str] = []

    def backend(req: VideoGenRequest) -> str:
        calls.append(req.prompt)
        return "s3://renders/clip.mp4"

    store = CreditReservationStore({"u-1": Decimal("0.50")})
    provider = VideoGenProvider(credits=store, backend_fn=backend)

    with pytest.raises(PermissionError):
        provider.generate(
            VideoGenRequest(
                user_id="u-1", prompt="Bangkok skyline", estimated_cost=Decimal("2.00")
            )
        )
    assert calls == []

    res = provider.generate(
        VideoGenRequest(
            user_id="u-1", prompt="Bangkok skyline", estimated_cost=Decimal("0.50")
        )
    )
    assert calls == ["Bangkok skyline"]
    assert res.asset_url == "s3://renders/clip.mp4"
    assert store.balance("u-1") == Decimal("0.00")
