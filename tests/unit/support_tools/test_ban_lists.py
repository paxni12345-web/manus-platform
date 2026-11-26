"""Unit tests for ban list management, expiry, unban, and audit log."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from packages.support_tools.ban_lists import BanListService, BanTargetKind


def test_ban_expiry_unban_and_audit_trail() -> None:
    svc = BanListService()
    t0 = datetime(2026, 6, 1, 12, 0, tzinfo=UTC)
    svc.ban(
        BanTargetKind.email_domain,
        "spam.example",
        reason="Disposable spam wave",
        actor_id="mod-1",
        ttl_hours=24,
        now=t0,
    )
    assert svc.is_banned(BanTargetKind.email_domain, "spam.example", now=t0) is True
    assert (
        svc.is_banned(
            BanTargetKind.email_domain,
            "spam.example",
            now=t0 + timedelta(hours=25),
        )
        is False
    )

    svc.unban(
        BanTargetKind.email_domain,
        "spam.example",
        reason="False positive resolved",
        actor_id="mod-2",
        now=t0 + timedelta(hours=2),
    )
    assert svc.is_banned(BanTargetKind.email_domain, "spam.example", now=t0) is False
    assert [a.action for a in svc.audit_log] == ["ban", "unban"]
