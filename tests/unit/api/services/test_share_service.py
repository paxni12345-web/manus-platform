"""Unit tests for apps/api/services/share_service.py."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from apps.api.services.share_service import ShareService
from packages.contracts.errors import AppError


def test_share_service_create_resolve_revoke_and_expiry() -> None:
    """Stores hashed token only, resolves valid links, and blocks revoked/expired."""
    now = [datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)]
    svc = ShareService(_now=lambda: now[0])

    token, rec = svc.create_share(task_id="t1", owner_user_id="u1", ttl_hours=2)
    assert token not in svc._by_hash
    assert svc.resolve_share(token).task_id == "t1"

    assert svc.revoke_share(share_id=rec.share_id, owner_user_id="u2") is False
    assert svc.revoke_share(share_id=rec.share_id, owner_user_id="u1") is True
    with pytest.raises(AppError):
        svc.resolve_share(token)

    token2, _ = svc.create_share(task_id="t2", owner_user_id="u1", ttl_hours=1)
    now[0] = now[0] + timedelta(hours=2)
    with pytest.raises(AppError):
        svc.resolve_share(token2)
