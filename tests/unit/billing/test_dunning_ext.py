"""Unit tests for bilingual soft-dunning notices and data retention guard."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from packages.billing.dunning import DunningStage, DunningState
from packages.billing.dunning_ext import NotificationLocale, build_dunning_notice


def test_suspended_account_never_deletes_customer_data_within_retention() -> None:
    now = datetime(2026, 6, 15, tzinfo=UTC)
    state = DunningState(
        owner="org-1",
        stage=DunningStage.suspended,
        first_failed_at=now - timedelta(days=10),
        failure_count=3,
    )
    notice_th = build_dunning_notice(state, locale=NotificationLocale.th, now=now)
    notice_en = build_dunning_notice(state, locale=NotificationLocale.en, now=now)

    assert notice_th.can_delete_customer_data is False
    assert notice_th.allow_read_only_access is True
    assert "ไม่มีการลบข้อมูล" in notice_th.body
    assert "retained safely" in notice_en.body
