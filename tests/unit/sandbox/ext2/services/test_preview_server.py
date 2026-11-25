"""Tests for authenticated temporary preview server."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.sandbox.ext2.services.preview_server import (
    PreviewAccessError,
    PreviewServer,
)


def test_unauthorized_user_blocked_and_expired_preview_closed() -> None:
    t0 = datetime(2026, 1, 1, 10, 0, 0, tzinfo=UTC)
    server = PreviewServer()
    spec, token = server.create_preview(
        task_id="task-1",
        owner_id="alice",
        port=3000,
        ttl_seconds=120,
        now=t0,
    )

    # Owner with valid token succeeds.
    assert (
        server.authorize(
            spec.preview_id,
            requester_id="alice",
            raw_token=token,
            now=t0 + timedelta(seconds=10),
        )
        == spec
    )

    # Different user cannot open URL.
    with pytest.raises(PreviewAccessError):
        server.authorize(
            spec.preview_id,
            requester_id="bob",
            raw_token=token,
            now=t0 + timedelta(seconds=10),
        )

    # Expired preview closes automatically.
    with pytest.raises(PreviewAccessError):
        server.authorize(
            spec.preview_id,
            requester_id="alice",
            raw_token=token,
            now=t0 + timedelta(seconds=125),
        )
    assert server.is_open(spec.preview_id, now=t0 + timedelta(seconds=125)) is False
